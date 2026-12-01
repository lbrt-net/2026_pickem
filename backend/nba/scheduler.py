"""Daily NBA schedule sync and the injury sync (1 AM daily; Mondays every 15 min 7 AM–11 PM, other days noon and 4 PM, + 6 and 8 PM on game days), run inside the web app (no extra Railway service).

- Every day at 3:00 AM Central, after the night's games are final.
- On boot, catch up if the last successful sync is over a day old (covers
  deploys/restarts that happened across 3 AM).
- Multiple instances (e.g. old + new container mid-deploy) are safe: the sync
  takes a Postgres advisory lock, so only one runs.
- Set NBA_SYNC_DISABLED=1 to turn it off (local dev).
"""
import asyncio
import logging
import os
from datetime import datetime, timedelta

from backend.config import CENTRAL

from . import injuries, nightly, schedule

log = logging.getLogger("nba.scheduler")
SYNC_HOUR = 3  # Central
STARTUP_DELAY = 60  # let the app finish booting first


def seconds_until_next_run(now: datetime | None = None) -> float:
    now = now or datetime.now(CENTRAL)
    target = now.replace(hour=SYNC_HOUR, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def _run(trigger: str) -> None:
    result = await asyncio.to_thread(schedule.sync, trigger)
    log.warning("nba schedule sync (%s): %s", trigger, result)
    await _snapshots(trigger)


def take_snapshots() -> dict:
    """The weekly recap's snapshots (fantasy_2026_27/snapshots.py), right after the 3 AM sync: before the day's games."""
    from backend.db import get_db
    from backend.fantasy_2026_27 import snapshots
    conn = get_db()
    try:
        with conn.cursor() as cur:
            out = snapshots.take_all(cur)
        conn.commit()
        # projection check (projection_log.py): this week's projections before its first game, last week's results
        from backend.fantasy_2026_27 import projection_log
        try:
            with conn.cursor() as cur:
                out["projection_log"] = projection_log.run(cur)
            conn.commit()
        except Exception as e:  # noqa: BLE001 — never stops the recap snapshots
            conn.rollback()
            log.exception("projection log failed")
            out["projection_log"] = f"failed: {e}"
        return out
    finally:
        conn.close()


async def _snapshots(trigger: str) -> None:
    try:
        log.warning("recap snapshots (%s): %s", trigger, await asyncio.to_thread(take_snapshots))
    except Exception:
        log.exception("recap snapshots failed")


async def run_forever() -> None:
    await asyncio.sleep(STARTUP_DELAY)
    try:
        age = await asyncio.to_thread(schedule.last_success_age_hours)
        if age is None or age > 24:
            await _run("startup")
    except Exception:
        log.exception("nba schedule startup catch-up failed")
    await _snapshots("startup")  # a restart across 3 AM still snapshots the day (kept only before its first game)

    while True:
        await asyncio.sleep(seconds_until_next_run())
        try:
            await _run("daily")
        except Exception:
            log.exception("nba schedule daily sync failed")


# Injuries (injuries.py, ESPN): Mondays often — the fantasy week starts Monday — every 15 minutes 7 AM–11 PM
# Central; the other days at noon and 4 PM Central, plus 6 PM and 8 PM on game days (2026-10-31: pregame news);
# every day at 1 AM for late-game news (2026-10-30). On boot, catch up if the last good sync is over a day old.
MONDAY_EVERY_MIN, MONDAY_FROM, MONDAY_TO = 15, 7, 23
DAILY_HOURS = (12, 16)
GAME_DAY_HOURS = (18, 20)
NIGHT_HOUR = 1
_keep: list = []


def game_days(now: datetime | None = None) -> set:
    """Central dates with an NBA game tipping off in the next 9 days (nba_games)."""
    from backend.db import get_db
    now = now or datetime.now(CENTRAL)
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""SELECT DISTINCT (tipoff_utc AT TIME ZONE 'America/Chicago')::date AS d FROM nba_games
                           WHERE tipoff_utc >= %s AND tipoff_utc < %s AND status NOT IN ('postponed', 'cancelled')""",
                        (now - timedelta(days=1), now + timedelta(days=9)))
            return {r["d"] for r in cur.fetchall()}
    finally:
        conn.close()


def next_injury_run(now: datetime | None = None, games: set | None = None) -> datetime:
    """The next injury sync after now; games = Central dates with a game (6 PM / 8 PM runs only on those)."""
    now = now or datetime.now(CENTRAL)
    games = games or set()
    t = now.replace(second=0, microsecond=0)
    for _ in range(8 * 24 * 4):  # step 15 minutes, at most 8 days ahead
        t += timedelta(minutes=15 - t.minute % 15)
        monday = t.weekday() == 0 and MONDAY_FROM <= t.hour < MONDAY_TO and t.minute % MONDAY_EVERY_MIN == 0
        daily = t.minute == 0 and (t.hour == NIGHT_HOUR or (t.weekday() != 0 and (
            t.hour in DAILY_HOURS or (t.hour in GAME_DAY_HOURS and t.date() in games))))
        if t > now and (monday or daily):
            return t
    return now + timedelta(days=1)


async def _injuries(trigger: str) -> None:
    try:
        result = await asyncio.to_thread(injuries.sync, trigger)
        if not result.get("ok"):
            log.warning("nba injury sync failed: %s", result.get("error"))
    except Exception:
        log.exception("nba injury sync failed")


async def injuries_forever() -> None:
    await asyncio.sleep(STARTUP_DELAY)
    age = await asyncio.to_thread(injuries.last_success_age_hours)
    if age is None or age > 24:
        await _injuries("startup")
    while True:
        try:
            games = await asyncio.to_thread(game_days)
        except Exception:
            log.exception("nba injury sync: couldn't read game days")
            games = set()
        await asyncio.sleep(max((next_injury_run(games=games) - datetime.now(CENTRAL)).total_seconds(), 1))
        await _injuries("scheduled")


# Lineup history (fantasy_2026_27/etch.py): wake at every lock moment — 5 minutes before each tip-off — and save the
# spots of whoever just locked, for the live league and the two sandboxes (the replay test league runs on its own
# clock and saves on roster changes). Checks again at least hourly in case the schedule changed.
LOCK_SCENARIOS = ("live", "test_pre", "test_post")


def lock_winprob(cur, scenario: str) -> int:
    """At the day's first lock (5 minutes before its first tip): a week's first day takes its win-chance snapshot now."""
    from datetime import timezone
    from backend.fantasy_2026_27 import engine, snapshots
    lg = engine.league(cur, scenario)
    if lg["sim_date"]:
        return 0
    now = datetime.now(timezone.utc)
    cur.execute("""SELECT min(tipoff_utc) AS t FROM nba_games WHERE season = %s AND game_date = %s AND game_type = 'regular'
                   AND missing_since IS NULL""", (lg["season"], engine.as_of(lg)))
    t = cur.fetchone()["t"]
    if not t or not (t - timedelta(minutes=6) <= now < t):
        return 0
    n = snapshots.take_winprob(cur, scenario, at_lock=True)
    if n:
        log.warning("win chance at lock-in (%s): %s matchups", scenario, n)
    return n


def etch_locks() -> dict:
    from datetime import timezone
    from backend.db import get_db
    from backend.fantasy_2026_27 import etch
    conn = get_db()
    out, nxt = {}, None
    try:
        with conn.cursor() as cur:
            for sc in LOCK_SCENARIOS:
                try:
                    out[sc] = etch.etch_league(cur, sc)
                    conn.commit()
                    lock_winprob(cur, sc)  # a week's first day: the "before" chance at lock-in (snapshots.waits_for_lock)
                    conn.commit()
                    t = etch.next_lock_at(cur, sc, datetime.now(timezone.utc))
                    nxt = t if t and (nxt is None or t < nxt) else nxt
                except ValueError:  # no such league
                    conn.rollback()
    finally:
        conn.close()
    return {"saved": out, "next": nxt}


async def locks_forever() -> None:
    from datetime import timezone
    await asyncio.sleep(STARTUP_DELAY)
    while True:
        try:
            r = await asyncio.to_thread(etch_locks)
            if any(r["saved"].values()):
                log.warning("lineup history saved at lock: %s", r["saved"])
            wait = (r["next"] - datetime.now(timezone.utc)).total_seconds() + 5 if r["next"] else 3600
        except Exception:
            log.exception("lineup history at lock failed")
            wait = 600
        await asyncio.sleep(min(max(wait, 5), 3600))


# Live games (live.py): sleeps until a minute before the next tip-off (from our schedule — no feed calls in between),
# then pulls every 30 seconds while a game is on and every minute while a game past its tip time hasn't started or
# finished; a pull that fails is retried in a minute.
async def live_forever() -> None:
    from . import live
    await asyncio.sleep(STARTUP_DELAY)
    while True:
        try:
            r = await asyncio.to_thread(live.pull_today)
            if r["games"]:
                log.warning("live pull: %s", [(g["game_id"], g["status"]) for g in r["games"]])
            wait = await asyncio.to_thread(live.next_wait)
        except Exception:
            log.exception("live pull failed")
            wait = 60
        await asyncio.sleep(wait)


# The NBA live feed from this server, every 10 minutes (live.probe_log → nba_feed_log, the Feed Log page; 2026-10-22).
async def feed_probe_forever() -> None:
    from . import live
    await asyncio.sleep(STARTUP_DELAY)
    while True:
        try:
            await asyncio.to_thread(live.probe_log)
        except Exception:
            log.exception("feed probe failed")
        await asyncio.sleep(600)


# The nightly box score + play-by-play job (nightly.py, NIGHTLY.md): 4:00 AM Central, after the 3 AM schedule sync.
# On boot, catch up if the last good run is over 26 hours old (a deploy across 4 AM).
NIGHTLY_HOUR = 4


async def _nightly(trigger: str) -> None:
    try:
        await asyncio.to_thread(nightly.run, trigger)
    except Exception:
        log.exception("nba nightly failed")
    try:  # the Recap tab's Draft Value, saved through last night's games (never built on a page visit)
        from backend.fantasy_2026_27 import recap
        log.warning("recap draft value (%s): %s", trigger, await asyncio.to_thread(recap.nightly_save))
    except Exception:
        log.exception("recap draft value failed")
    try:  # the Mid-Season Report (admin only, /reports/midseason): rebuilt nightly until week 9 is final, then frozen
        from backend.fantasy_2026_27 import midseason
        log.warning("midseason report (%s): %s", trigger, await asyncio.to_thread(midseason.build))
    except Exception:
        log.exception("midseason report failed")


async def nightly_forever() -> None:
    await asyncio.sleep(STARTUP_DELAY * 2)
    age = await asyncio.to_thread(nightly.last_success_age_hours)
    if age is None or age > 26:
        await _nightly("startup")
    else:
        try:  # first deploy of the Mid-Season Report: build it now rather than at 4 AM
            from backend.fantasy_2026_27 import midseason
            log.warning("midseason report (startup): %s", await asyncio.to_thread(midseason.build_if_missing))
        except Exception:
            log.exception("midseason report failed")
    while True:
        now = datetime.now(CENTRAL)
        target = now.replace(hour=NIGHTLY_HOUR, minute=0, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        await asyncio.sleep((target - now).total_seconds())
        await _nightly("scheduled")


# The Mid-Season Report's live numbers (2026-11-16): every 10 minutes while a game is on (or just ended), a rebuild from
# fresh numbers that keeps the nightly build's finicky cards (midseason.build live=True).
MIDSEASON_LIVE_EVERY = 600


async def midseason_live_forever() -> None:
    from backend.fantasy_2026_27 import midseason
    await asyncio.sleep(STARTUP_DELAY * 3)
    while True:
        await asyncio.sleep(MIDSEASON_LIVE_EVERY)
        try:
            if await asyncio.to_thread(midseason.games_moving):
                log.warning("midseason report (live): %s", await asyncio.to_thread(midseason.build, False, True))
        except Exception:
            log.exception("midseason report (live) failed")


def start() -> asyncio.Task | None:
    if os.environ.get("NBA_SYNC_DISABLED") == "1":
        return None
    # Only the fantasy-rebuild deploy runs background jobs (2026-11-30): pushes to main by mistake (Nov 23–25) started a
    # second copy of the app from main that ran every job twice. Any copy built from another branch serves pages only.
    branch = os.environ.get("RAILWAY_GIT_BRANCH")
    if branch and branch != "fantasy-rebuild":
        log.warning("background jobs off: deployed from branch %s, not fantasy-rebuild", branch)
        return None
    _keep.append(asyncio.create_task(injuries_forever()))  # hold a reference so the task isn't collected
    _keep.append(asyncio.create_task(locks_forever()))
    _keep.append(asyncio.create_task(live_forever()))
    _keep.append(asyncio.create_task(feed_probe_forever()))
    _keep.append(asyncio.create_task(nightly_forever()))
    _keep.append(asyncio.create_task(midseason_live_forever()))
    return asyncio.create_task(run_forever())
