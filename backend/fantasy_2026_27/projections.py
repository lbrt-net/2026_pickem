"""Draft pool and projections, per NBA season (fantasy_pool).

- Who's in the pool for a season: the players loaded for it (source "roster": rostered when the pool was
  built), plus anyone who plays a regular-season game that season and isn't in it yet (source "detected",
  added automatically on the next read), plus commissioner additions (source "manual").
- What it holds: PROJ AVG (projected fantasy points per game played), the player's position for that season
  (one of G / F / C), his NBA team, flags, and his weekly-best curve (proj_week: expected best / floor /
  ceiling for 1..10 games in a fantasy week). Blank PROJ AVG is fine: the player is still draftable, he just
  sorts last.
- PROJ MAX: the curve applied to the season's schedule — each fantasy week, his NBA team's game count and his
  availability (availability.py: chance of a zero-game week, else each game with chance q; season-ending injuries
  left out) give the chance he plays 0..n games, and the curve at each count is weighted by it; weeks before a
  current injury's return date are 0; PROJ MAX is the average over the season's weeks (playoff weeks included, fused
  2-week periods as one week). The curves are made once, before the season; the weeks (proj_weeks, proj_max) are
  rebuilt on the schedule as it stands after every injury pull — players by apply_schedule, NBA teams by
  reapply_team_schedule (nba/injuries.py).
- Built offline (scripts/projection_study/, rules in PROJECTIONS.md) and loaded with
  scripts/load_projections.py → POST /fantasy/2026_27/admin/pool.
- A season with no pool rows behaves exactly as before (pool = every player in fantasy_players,
  ranked on box-score averages).
"""

from datetime import date, datetime, timedelta
from math import comb, erf

from psycopg2.extras import Json

from .weeks import season_weeks, week_for

COLUMNS = ("player_id", "name", "nba_team", "position", "proj_avg", "proj_lo", "proj_hi", "flags", "proj_week")


def league_season(cur, scenario: str) -> str | None:
    cur.execute("SELECT season FROM fantasy_leagues WHERE scenario = %s", (scenario,))
    r = cur.fetchone()
    return r["season"] if r else None


def is_active(cur, season: str | None) -> bool:
    if not season:
        return False
    cur.execute("SELECT 1 FROM fantasy_pool WHERE season = %s LIMIT 1", (season,))
    return cur.fetchone() is not None


def _ensure_players(cur, season: str) -> None:
    """Every pool player needs a fantasy_players row (rosters, picks and lineups point at it).
    Rookies and new arrivals get one with no stats. The pool's position wins over an older one (2026-10-17: 134
    players kept an older G/F/C here, so seating, lineups and the transaction log disagreed with the pages)."""
    cur.execute("""
        INSERT INTO fantasy_players (id, name, position, nba_team)
        SELECT player_id, name, position, nba_team FROM fantasy_pool WHERE season = %s
        ON CONFLICT (id) DO UPDATE SET position = COALESCE(EXCLUDED.position, fantasy_players.position),
                                       nba_team = COALESCE(EXCLUDED.nba_team, fantasy_players.nba_team)
    """, (season,))


def detect(cur, season: str) -> int:
    """Add players who've played a regular-season game this season but aren't in the pool."""
    cur.execute("""
        WITH new AS (
            SELECT DISTINCT ON (g.player_id) g.player_id, g.player_name, g.team
            FROM nba_player_games g
            WHERE g.season = %(s)s AND g.minutes > 0 AND substr(g.game_id, 3, 1) = '2'
              AND NOT EXISTS (SELECT 1 FROM fantasy_pool p WHERE p.season = %(s)s AND p.player_id = g.player_id)
            ORDER BY g.player_id, g.game_id DESC
        ), pos AS (
            SELECT DISTINCT ON (player_id) player_id, position
            FROM nba_player_games WHERE position IS NOT NULL AND player_id IN (SELECT player_id FROM new)
            GROUP BY player_id, position ORDER BY player_id, count(*) DESC
        )
        INSERT INTO fantasy_pool (season, player_id, name, nba_team, position, source)
        SELECT %(s)s, n.player_id, n.player_name, n.team, COALESCE(pos.position, 'F'), 'detected'
        FROM new n LEFT JOIN pos ON pos.player_id = n.player_id
        ON CONFLICT DO NOTHING
    """, {"s": season})
    added = cur.rowcount
    if added:
        _ensure_players(cur, season)
    return added


_POOL_CACHE: dict = {}  # season -> (built at, pool): the pool changes a few times a day at most (2026-10-17 speed pass)
POOL_TTL = 120


def clear_cache() -> None:
    _POOL_CACHE.clear()


def pool(cur, season: str | None) -> dict | None:
    """player_id → pool row for the season, or None when the season has no pool (old behavior). Cached 2 minutes (the
    new-player check included); loading projections clears it."""
    import time
    hit = _POOL_CACHE.get(season)
    if hit and time.time() - hit[0] < POOL_TTL:
        return hit[1]
    out = _pool(cur, season)
    _POOL_CACHE[season] = (time.time(), out)
    return out


def _pool(cur, season: str | None) -> dict | None:
    if not is_active(cur, season):
        return None
    detect(cur, season)
    cur.execute("SELECT * FROM fantasy_pool WHERE season = %s", (season,))
    return {r["player_id"]: dict(r) for r in cur.fetchall()}


def pool_for(cur, scenario: str) -> dict | None:
    return pool(cur, league_season(cur, scenario))


def load(cur, season: str, rows: list, source: str = "roster", replace: bool = False) -> dict:
    clear_cache()
    """Upsert pool rows. replace=True first removes this season's rows from the same source
    (e.g. a re-run of the projections); detected and manual rows are kept."""
    if source not in ("roster", "manual", "detected"):
        raise ValueError("source must be roster, manual or detected")
    if replace:
        cur.execute("DELETE FROM fantasy_pool WHERE season = %s AND source = %s", (season, source))
    n = 0
    for r in rows:
        if not r.get("player_id") or not r.get("name"):
            continue
        pos = (r.get("position") or "F").strip().upper()[:1]
        if pos not in ("G", "F", "C"):
            pos = "F"
        curve = r.get("proj_week")
        if curve is not None and not (isinstance(curve, dict) and all(isinstance(curve.get(k), list) and curve[k] for k in ("e", "p25", "p90"))):
            raise ValueError(f"proj_week for {r['player_id']} needs e / p25 / p90 lists")
        vals = [str(r["player_id"]), r["name"], r.get("nba_team"), pos] + \
               [None if r.get(k) in (None, "") else float(r[k]) for k in ("proj_avg", "proj_lo", "proj_hi")] + [r.get("flags") or None]
        cur.execute("""
            INSERT INTO fantasy_pool (season, player_id, name, nba_team, position, proj_avg, proj_lo, proj_hi, flags, source, proj_week)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (season, player_id) DO UPDATE SET
              name = EXCLUDED.name, nba_team = EXCLUDED.nba_team, position = EXCLUDED.position,
              proj_avg = EXCLUDED.proj_avg, proj_lo = EXCLUDED.proj_lo, proj_hi = EXCLUDED.proj_hi,
              flags = EXCLUDED.flags, source = EXCLUDED.source, proj_week = EXCLUDED.proj_week, updated_at = now()
        """, (season, *vals, source, Json(curve) if curve else None))
        n += 1
    _ensure_players(cur, season)
    applied = apply_schedule(cur, season)
    cur.execute("SELECT count(*) AS n, count(proj_avg) AS proj FROM fantasy_pool WHERE season = %s", (season,))
    c = cur.fetchone()
    return {"season": season, "loaded": n, "pool": c["n"], "with_proj": c["proj"], **applied}


SEASON_GAMES = 82


# Preseason projection + what he's done lately (commissioner, 2026-10-20; DECISIONS.md "Weekly projections"): once he's
# played at least 4 games in the last 4 weeks (this week and the 3 before), his number is 25% his preseason projection
# + 75% his average over those 4 weeks — a moving window, so a hot or cold month moves him and an old one stops
# counting. Fewer than 4 games in the window (hurt, just signed) = his preseason projection. One rule for every
# projection that blends (the week total, the number under each game, the recap's frozen week, the player header).
RECENT_WEEKS = 4
MIN_RECENT_GAMES = 4
PRESEASON_SHARE = 0.25


def recent_start(weeks: list[dict], today) -> "date | None":
    """First day of the 4-week window ending this week."""
    cur = week_for(weeks, today)
    if not cur:
        return None
    i = next(k for k, w in enumerate(weeks) if w["week"] == cur["week"])
    return weeks[max(0, i - (RECENT_WEEKS - 1))]["start"]


def season_weight(recent_games: int) -> float:
    """Weight on his last-4-weeks average: 0.75 once he has 4+ games in the window, else 0 (preseason only)."""
    return 1 - PRESEASON_SHARE if recent_games >= MIN_RECENT_GAMES else 0.0


# His swing (game-to-game spread) is his own, over his games in the last 20 weeks — this season's weeks so far, the rest
# from the end of last season — with no preseason blend (commissioner, 2026-10-27; the preseason swing was built from
# the same games). 4 weeks was too few: Edwards' first 4 games, one a 34-point clutch night, read as a 0.65 spread and
# projected 79.6 off a 79; stars beat 2.1× their average in ~1% of games (3 seasons), nearly all big clutch nights.
# Under 10 games in the window (rookies, long injuries) = the preseason model's swing.
SPREAD_WEEKS = 20
MIN_SPREAD_GAMES = 10


def _prev_season(season: str) -> str:
    if not season[:4].isdigit():  # the live-test league: last real season
        return "2025-26"
    y = int(season[:4]) - 1
    return f"{y}-{str(y + 1)[2:]}"


def spread_since(cur, season: str, weeks: list[dict], today) -> "date | None":
    """First day of the 20-week swing window ending this week: within this season once 20 weeks have passed, else the
    weeks still missing come from the end of last season's regular season. None = no last season loaded (this season only)."""
    w = week_for(weeks, today)
    passed = next((k + 1 for k, x in enumerate(weeks) if w and x["week"] == w["week"]), 0)
    if passed >= SPREAD_WEEKS:
        return weeks[passed - SPREAD_WEEKS]["start"]
    cur.execute("SELECT max(game_date) AS d FROM nba_games WHERE season = %s AND game_type = 'regular'", (_prev_season(season),))
    last = (cur.fetchone() or {}).get("d")
    return last - timedelta(days=7 * (SPREAD_WEEKS - passed) - 1) if last else None


def game_cv(curve: dict | None, games: list[float]) -> float:
    """His game-to-game spread as a share of his number: his own over his games in the 20-week window (spread_since),
    10+ games there; else the preseason model's (from its curve: best of 2 − best of 1 = 0.564 SD). The weekly
    number and the recap's frozen projection both use this."""
    own = sum(games) / len(games) if games else 0.0
    if len(games) >= MIN_SPREAD_GAMES and own > 0:
        return (sum((x - own) ** 2 for x in games) / len(games)) ** 0.5 / own
    c = (curve or {}).get("e") or []
    return (c[1] - c[0]) / 0.5642 / c[0] if len(c) > 1 and c[0] > 0 else 0.35


def blend(pre: float | None, recent: list[float]) -> float | None:
    """Per-game number: 25% preseason PROJ AVG + 75% his average over the last 4 weeks (4+ games there)."""
    if not recent:
        return pre
    own = sum(recent) / len(recent)
    if pre is None:
        return own
    w = season_weight(len(recent))
    return (1 - w) * pre + w * own


# From Week 7 on (commissioner, 2026-11-30; DECISIONS.md "Weekly projections"; backtest PROJECTIONS.md "Weekly blend
# backtest"): finished weeks only (a week is done at Monday 12:00 am), clutch split out as noise.
#   prior  = (10 × clutch-free preseason PROJ AVG + his clutch-free points this season) ÷ (10 + his games)
#   number = 70% prior + 30% his clutch-free average over the last 4 finished weeks (no games there = the prior)
#            + expected clutch: −0.0667 + 0.0278 × PTS/G + 0.1144 × clutch PTS/G this season + 0.2558 × clutch PTS/G
#              over the 3 seasons before (under 3 games this season = the 3-season number), in clutch points.
# Weeks 1–6 keep the 25/75 rule above; nothing already saved is rebuilt.
V2_FROM_WEEK = 7
PRIOR_GAMES = 10
PRIOR_SHARE = 0.7
FINISHED_WEEKS = 4
CLUTCH_FIT = (-0.0667, 0.0278, 0.1144, 0.2558)  # intercept, PTS/G, clutch/G this season, clutch/G 3 seasons before
CLUTCH_MIN_GAMES = 3


def v2_active(weeks: list[dict], today) -> bool:
    cur = week_for(weeks, today)
    return bool(cur and cur["week"] >= V2_FROM_WEEK)


def clutch_fp(rules: dict, clutch_pts: float) -> float:
    """What clutch points are worth under the rules (every player component on a clutch_* stat)."""
    from . import scoring as scoring_mod
    comps = [c for c in rules["player"]["components"] if c["stat"].startswith("clutch_")]
    return scoring_mod.points({"components": comps}, {"clutch_pts": clutch_pts}) if comps and clutch_pts else 0.0


def inseason_inputs(cur, season: str, weeks: list[dict], today, rules: dict, ids=None) -> dict:
    """The v2 rule's inputs, finished weeks only (games before this week's Monday): entity id → {"season": clutch-free
    game scores this season, "recent": those in the last 4 finished weeks, "n", "pts", "clutch"} (players and NBA
    teams; a team has no clutch)."""
    from .logic import player_points, team_game_points
    from . import scoring as scoring_mod
    cur_w = week_for(weeks, today)
    if not cur_w:
        return {}
    i = next(k for k, w in enumerate(weeks) if w["week"] == cur_w["week"])
    before, rec_from = cur_w["start"], weeks[max(0, i - FINISHED_WEEKS)]["start"]
    out = {}
    q = """SELECT pg.player_id, g.game_date, pg.pts, pg.fgm, pg.fga, pg.fg3m, pg.ftm, pg.fta, pg.oreb, pg.dreb, pg.ast, pg.stl,
                  pg.blk, pg.tov, pg.blkd, pg.clutch_pts
           FROM nba_player_games pg JOIN nba_games g ON g.game_id = pg.game_id
           WHERE pg.season = %s AND g.game_type = 'regular' AND pg.minutes > 0 AND g.game_date < %s"""
    args = [season, before]
    if ids is not None:
        q += " AND pg.player_id = ANY(%s::text[])"
        args.append(list(ids))
    cur.execute(q, args)
    for r in cur.fetchall():
        c = r["clutch_pts"] or 0
        p = player_points(r, rules) - clutch_fp(rules, c)
        d = out.setdefault(r["player_id"], {"season": [], "recent": [], "n": 0, "pts": 0.0, "clutch": 0.0})
        d["season"].append(p)
        if r["game_date"] >= rec_from:
            d["recent"].append(p)
        d["n"] += 1
        d["pts"] += r["pts"] or 0
        d["clutch"] += c
    cur.execute("""SELECT game_id, game_date, home_team, away_team, home_score, away_score FROM nba_games
                   WHERE season = %s AND game_type = 'regular' AND status = 'final' AND missing_since IS NULL AND game_date < %s""",
                (season, before))
    games = cur.fetchall()
    tx = scoring_mod.team_extras(cur, [g["game_id"] for g in games])
    for g in games:
        for t, mine, theirs in ((g["home_team"], g["home_score"], g["away_score"]), (g["away_team"], g["away_score"], g["home_score"])):
            if ids is not None and t not in ids:
                continue
            p = team_game_points(mine > theirs, mine, theirs, rules, tx.get((g["game_id"], t)))
            d = out.setdefault(t, {"season": [], "recent": [], "n": 0, "pts": 0.0, "clutch": 0.0})
            d["season"].append(p)
            if g["game_date"] >= rec_from:
                d["recent"].append(p)
            d["n"] += 1
    return out


def expected_clutch(inp: dict | None, clutch_3yr: float) -> float:
    """Expected clutch points per game (CLUTCH_FIT); under 3 games this season = his 3-season clutch per game."""
    if not inp or inp["n"] < CLUTCH_MIN_GAMES:
        return clutch_3yr
    a, b_pts, b_cl, b_3 = CLUTCH_FIT
    return max(0.0, a + b_pts * inp["pts"] / inp["n"] + b_cl * inp["clutch"] / inp["n"] + b_3 * clutch_3yr)


def blend_v2(pre: float | None, inp: dict | None, rules: dict, clutch_3yr: float | None = None) -> float | None:
    """Per-game number from Week 7 on. pre = his preseason PROJ AVG (clutch in, as stored); clutch_3yr = the preseason
    build's 3-season clutch points per game (players; None = an NBA team, no clutch)."""
    season = (inp or {}).get("season") or []
    recent = (inp or {}).get("recent") or []
    player = clutch_3yr is not None
    pre_nc = None if pre is None else pre - (clutch_fp(rules, clutch_3yr) if player else 0.0)
    if pre_nc is None and not season:
        return None
    prior = (PRIOR_GAMES * pre_nc + sum(season)) / (PRIOR_GAMES + len(season)) if pre_nc is not None else sum(season) / len(season)
    level = PRIOR_SHARE * prior + (1 - PRIOR_SHARE) * sum(recent) / len(recent) if recent else prior
    return level + (clutch_fp(rules, expected_clutch(inp, clutch_3yr)) if player else 0.0)


def team_games(cur, season: str, weeks: list[dict]) -> dict:
    """NBA team → {fantasy week: regular-season games that week}.

    Before the season, the NBA Cup's December games aren't on the schedule yet: knockout games are placeholders
    with no teams, and the makeup games for teams that don't advance are added once group play ends. So each team
    is short of 82 games, and the shortfall is added to the fantasy week holding the last placeholder (the Cup
    semifinal / final week, where the makeup games are played — in 2025-26 that week still had only 56 team-games). Counts only the weeks inside the fantasy season."""
    cur.execute("""
        SELECT game_date, home_team, away_team FROM nba_games
        WHERE season = %s AND game_type = 'regular' AND missing_since IS NULL AND game_date IS NOT NULL
    """, (season,))
    out, total, placeholder = {}, {}, None
    for g in cur.fetchall():
        if not g["home_team"] or not g["away_team"]:
            placeholder = max(placeholder, g["game_date"]) if placeholder else g["game_date"]
            continue
        for t in (g["home_team"], g["away_team"]):
            total[t] = total.get(t, 0) + 1
            w = week_for(weeks, g["game_date"])
            if w:
                out.setdefault(t, {}).setdefault(w["week"], 0)
                out[t][w["week"]] += 1
    cup = week_for(weeks, placeholder) if placeholder else None
    if cup:
        for t, n in total.items():
            if n < SEASON_GAMES:
                out[t][cup["week"]] = out[t].get(cup["week"], 0) + SEASON_GAMES - n
    return out


def team_game_dates(cur, season: str, weeks: list[dict]) -> dict:
    """NBA team → {fantasy week: [game dates]} (scheduled games with both teams known)."""
    cur.execute("""SELECT game_date, home_team, away_team FROM nba_games WHERE season = %s AND game_type = 'regular'
                   AND missing_since IS NULL AND game_date IS NOT NULL AND home_team IS NOT NULL AND away_team IS NOT NULL""", (season,))
    out: dict = {}
    for g in cur.fetchall():
        w = week_for(weeks, g["game_date"])
        if w:
            for t in (g["home_team"], g["away_team"]):
                out.setdefault(t, {}).setdefault(w["week"], []).append(g["game_date"])
    return out


def _games_dist(n: int, avail: dict | None) -> list[float]:
    """Chance he plays 0..n of his team's n games in a week. Without availability: all n. With it (availability.py):
    a zero-game week with chance `zero` (injuries cluster), else each game with chance `q`."""
    if not avail:
        return [0.0] * n + [1.0]
    z, q = avail["zero"], avail["q"]
    dist = [(1 - z) * comb(n, k) * q ** k * (1 - q) ** (n - k) for k in range(n + 1)]
    dist[0] += z
    return dist


def week_best(level: float, cv: float, factors: list[float], avail: dict | None, floor: float | None,
              qs: list[float] | None = None) -> float:
    return week_dist(level, cv, factors, avail, floor, qs)[0]


Q_N = 100  # quantiles of a week handed to the win chance (week_dist out_q)


def week_dist(level: float, cv: float, factors: list[float], avail: dict | None, floor: float | None,
              qs: list[float] | None = None, extra: list | None = None, out_q: list | None = None) -> tuple[float, float]:
    """Expected best game of the week when each game has its own number (commissioner, 2026-10-18): game i ~
    Normal(level × factor_i, cv × level × factor_i), played with chance q (a zero-game week with chance `zero`, as
    _games_dist), never below `floor` (his best already this week; 0 if none). Two games of 27.1 and 28.1 beat two of 27.6.
    Returns (expected best, its variance) — the variance is how much his week can still swing (the win chance).
    `extra`: games given directly as (mean, sd, chance) — a game in progress, projected to its end with the spread of
    the minutes still to come (2026-11-08: a live game counted as a sure number, so a matchup read 0% at halftime).
    `out_q`: a list to fill with Q_N evenly spaced quantiles of the week (the win chance reads the real shape, floor and
    long upper tail, not a normal curve: 2026-12-05, Rockets needing 38+ in their last game read 0.7%)."""
    f0 = floor if floor is not None else 0.0
    if level <= 0:
        factors = []
    if not factors and not extra:
        return f0, 0.0
    z, q = (avail["zero"], avail["q"]) if avail else (0.0, 1.0)
    qs = qs if qs is not None else [q] * len(factors)  # each game's own chance (lineup._chances), else q for all
    ms = [(level * f, max(cv * level * f, 0.01), qi) for f, qi in zip(factors, qs)]
    ms += [(m, max(sd, 0.01), qi) for m, sd, qi in (extra or [])]
    hi = max(m + 6 * s for m, s, _ in ms)
    if f0 >= hi:
        return f0, 0.0
    n = 400
    step = (hi - f0) / n
    tail = tail2 = 0.0
    grid = []

    def cdf_at(t):
        c = 1.0
        for m, s, qi in ms:
            c *= 1 - qi + qi * 0.5 * (1 + erf((t - m) / (s * 1.4142135623730951)))
        return c
    for i in range(n):
        t = f0 + (i + 0.5) * step
        cdf = cdf_at(t)
        grid.append((t, cdf))
        tail += (1 - cdf) * step
        tail2 += 2 * t * (1 - cdf) * step       # E[M²] = f0² + ∫ 2t·P(M > t) dt
    m1, m2 = f0 + tail, f0 * f0 + tail2
    if out_q is not None:  # P(M ≤ t) = z + (1 − z)·cdf(t) from the floor up (a zero-game week sits at the floor)
        at_floor = z + (1 - z) * cdf_at(f0)
        k = 0
        for j in range(Q_N):
            u = (j + 0.5) / Q_N
            if u <= at_floor:
                out_q.append(round(f0, 2))
                continue
            while k < n - 1 and z + (1 - z) * grid[k][1] < u:
                k += 1
            out_q.append(round(grid[k][0], 2))
    mean = z * f0 + (1 - z) * m1
    return mean, max(0.0, z * f0 * f0 + (1 - z) * m2 - mean * mean)


def week_projection(curve: dict, games_by_week: dict, weeks: list[dict], avail: dict | None = None,
                    out_until: date | None = None, dates_by_week: dict | None = None, today: date | None = None) -> list[dict]:
    """His projected weekly score for each fantasy week: the curve at the number of games he plays, weighted by the
    chance of playing each number (availability) — 0 games = 0. A week that ends before a known injury's return date
    (out_until, current ESPN report) is 0. Only games from today on (today given): an injury now says nothing about
    games already played (2026-12-13: the pop-up's week strip showed every past week of an injured player as Out)."""
    out = []
    lo = today or date.min
    for w in weeks:
        n = games_by_week.get(w["week"], 0)
        if not out_until or w["start"] >= out_until or w["end"] < lo:
            n_play = n
        elif dates_by_week:
            # the games he can play: those before today and those on or after his return date (2026-10-19 / 12-13)
            n_play = sum(1 for d in dates_by_week.get(w["week"], []) if not (lo <= d < out_until))
        else:
            n_play = 0 if w["end"] < out_until else n
        dist = _games_dist(n_play, avail) if n_play else [1.0]
        # games = his team's games; can = the ones he's eligible for (0 before an Out player's return, his return
        # week only the games from that date on); plays = how many he's expected to play
        row = {"week": w["week"], "games": n, "can": n_play, "plays": round(sum(k * p for k, p in enumerate(dist)), 2)}
        for key in ("e", "p25", "p90"):
            c = curve[key]
            row[key] = round(sum(p * c[min(k, len(c)) - 1] for k, p in enumerate(dist) if k), 2)
        # "on" = the same week given he isn't out all of it (only his scattered misses inside it): what the draft list
        # and card show as PROJ MAX / low / high; the plain values (with zero weeks) make the season value
        if n_play:
            don = _games_dist(n_play, {**avail, "zero": 0.0}) if avail else dist
            for key in ("e", "p25", "p90"):
                c = curve[key]
                row[key + "_on"] = round(sum(p * c[min(k, len(c)) - 1] for k, p in enumerate(don) if k), 2)
        out.append(row)
    return out


def apply_schedule(cur, season: str) -> dict:
    """Once, at load time: every pool player with a curve gets PROJ MAX and his per-week projection from the
    season's schedule as it stands (league default week rules), his availability (how many of each week's games he
    plays; season-ending injuries left out) and any injury he's out with right now."""
    weeks = season_weeks(cur, season)
    if not weeks:
        return {"proj_max": 0, "note": f"no schedule loaded for {season}"}
    tg = team_games(cur, season, weeks)
    tdates = team_game_dates(cur, season, weeks)
    # known injuries right now (nba_injuries, ESPN): Out with a return date → weeks before it are 0
    cur.execute("""SELECT player_id, return_date FROM nba_injuries
                   WHERE status IN ('Out', 'Out For Season', 'Suspension') AND return_date IS NOT NULL AND player_id IS NOT NULL""")
    out_until = {r["player_id"]: r["return_date"] for r in cur.fetchall()}
    from backend.config import CENTRAL  # the league's date
    today = datetime.now(CENTRAL).date()
    cur.execute("SELECT player_id, nba_team, proj_week FROM fantasy_pool WHERE season = %s AND proj_week IS NOT NULL", (season,))
    n = 0
    for r in cur.fetchall():
        if r["nba_team"] not in tg:  # no NBA team (unsigned): no schedule, no PROJ MAX
            cur.execute("UPDATE fantasy_pool SET proj_max = NULL, proj_weeks = NULL WHERE season = %s AND player_id = %s", (season, r["player_id"]))
            continue
        curve = r["proj_week"]
        wp = week_projection(curve, tg[r["nba_team"]], weeks, curve.get("avail"), out_until.get(r["player_id"]),
                             tdates.get(r["nba_team"]), today)
        # The curve's availability summary follows the weeks: expected games = the games he's expected to play on this
        # schedule (current injuries and return dates included); the injury-free figure stays as games_healthy.
        if curve.get("avail"):
            av = curve["avail"]
            av.setdefault("games_healthy", av.get("games"))
            av["games"] = round(sum(x["plays"] for x in wp), 1)
        cur.execute("UPDATE fantasy_pool SET proj_max = %s, proj_weeks = %s, proj_week = %s WHERE season = %s AND player_id = %s",
                    (round(sum(x["e"] for x in wp) / len(wp), 2), Json(wp), Json(curve), season, r["player_id"]))
        n += 1
    return {"proj_max": n, "weeks": len(weeks)}


def apply_team_schedule(cur, season: str, rules_team: dict | None = None) -> dict:
    """Same as apply_schedule for NBA teams (fantasy_team_pool): each team's weekly curve from its game model
    (lineup.team_game_dist: the 7 TEAM stats drawn together, scored by the rules — 2026-12-05), its points allowed
    moved so its average game is the stored PROJ AVG (the roster-defense projection, 2026-10-08); then its per-week
    projection on the season's schedule (a team plays every game), PROJ MAX = the weeks' average, MAX low / high =
    the weeks' average p25 / p90 over the weeks it has games."""
    from . import scoring, team_game
    from .lineup import team_game_dist
    weeks = season_weeks(cur, season)
    if not weeks:
        return {"teams": 0, "note": f"no schedule loaded for {season}"}
    side = rules_team or scoring.DEFAULT_RULES["team"]
    tg = team_games(cur, season, weeks)
    cur.execute("SELECT team, proj_avg FROM fantasy_team_pool WHERE season = %s", (season,))
    n = 0
    for r in cur.fetchall():
        if r["team"] not in tg:
            continue
        dist = team_game_dist(cur, season, date.today(), {"team": side}, r["team"])
        mean = team_game.centre(dist["mean"], side, r["proj_avg"], dist["scale"]) if r["proj_avg"] is not None else dist["mean"]
        totals = team_game.score(side, team_game.draw(mean, team_game.normal_scores(20000, seed=0), dist["scale"]))
        _team_weeks(cur, season, r["team"], team_game.curve(totals, side["week"]), tg[r["team"]], weeks)
        n += 1
    return {"teams": n, "weeks": len(weeks)}


def _team_weeks(cur, season: str, team: str, curve: dict, games_by_week: dict, weeks: list[dict]) -> None:
    """Write one NBA team's curve, per-week projection, PROJ MAX (the weeks' average) and MAX low / high (the weeks'
    average p25 / p90 over the weeks it has games)."""
    wp = week_projection(curve, games_by_week, weeks)
    played = [x for x in wp if x["games"]]
    cur.execute("""UPDATE fantasy_team_pool SET proj_week = %s, proj_weeks = %s, proj_max = %s, max_low = %s, max_high = %s
                   WHERE season = %s AND team = %s""",
                (Json(curve), Json(wp), round(sum(x["e"] for x in wp) / len(wp), 2),
                 round(sum(x["p25"] for x in played) / len(played), 2) if played else None,
                 round(sum(x["p90"] for x in played) / len(played), 2) if played else None, season, team))


def reapply_team_schedule(cur, season: str) -> dict:
    """The NBA teams' side of apply_schedule, run with it after every injury pull (2026-12-07): each team's per-week
    games and projection, PROJ MAX and MAX low / high rebuilt from its stored curve on the schedule and the league's
    weeks as they stand now. Before, they stayed as the team pool was loaded: preseason, the Cup's makeup games were
    guessed into the Cup final's week (every team read 3 games Dec 7–13 against the real 2) and the Championship was
    one 2-week week. The curve itself (the game model) changes only when the team pool is reloaded."""
    weeks = season_weeks(cur, season)
    if not weeks:
        return {"teams": 0, "note": f"no schedule loaded for {season}"}
    tg = team_games(cur, season, weeks)
    cur.execute("SELECT team, proj_week FROM fantasy_team_pool WHERE season = %s AND proj_week IS NOT NULL", (season,))
    n = 0
    for r in cur.fetchall():
        if r["team"] in tg:
            _team_weeks(cur, season, r["team"], r["proj_week"], tg[r["team"]], weeks)
            n += 1
    return {"teams": n, "weeks": len(weeks)}


def record_build(cur, season: str, side: str, rules_side: dict) -> str:
    """Remember which ruleset ("player" or "team") the projections just loaded were built for."""
    from . import scoring
    v = scoring.side_version(rules_side)
    cur.execute("""
        INSERT INTO fantasy_proj_builds (season, side, rules, version) VALUES (%s, %s, %s, %s)
        ON CONFLICT (season, side) DO UPDATE SET rules = EXCLUDED.rules, version = EXCLUDED.version, loaded_at = now()
    """, (season, side, Json(rules_side), v))
    return v


def build_status(cur, scenario: str) -> dict | None:
    """Per side: are the loaded projections built for the league's current scoring rules?
    {"player": {"version", "built_for", "loaded_at", "stale", "changes": [plain words]}, "team": {...}}; a side with
    projections loaded but no record (loaded before records existed) has built_for None and stale True."""
    from . import scoring
    season = league_season(cur, scenario)
    if not season:
        return None
    rules = scoring.league_rules(cur, scenario)
    cur.execute("SELECT side, rules, version, loaded_at FROM fantasy_proj_builds WHERE season = %s", (season,))
    built = {r["side"]: r for r in cur.fetchall()}
    cur.execute("SELECT EXISTS (SELECT 1 FROM fantasy_pool WHERE season = %(s)s AND proj_avg IS NOT NULL) AS player, "
                "EXISTS (SELECT 1 FROM fantasy_team_pool WHERE season = %(s)s AND proj_max IS NOT NULL) AS team", {"s": season})
    has = cur.fetchone()
    out = {}
    for side in ("player", "team"):
        if not has[side]:
            out[side] = None
            continue
        now, b = scoring.side_version(rules[side]), built.get(side)
        out[side] = {"version": now, "built_for": b["version"] if b else None,
                     "loaded_at": b["loaded_at"].isoformat() if b else None,
                     "stale": not b or b["version"] != now,
                     "changes": scoring.changes(b["rules"], rules[side]) if b and b["version"] != now else []}
    return {"season": season, **out}


def by_games(proj_weeks: list[dict]) -> list[dict]:
    """His season's weeks split by game count: how many, and the projected max in each."""
    groups = {}
    for w in proj_weeks or []:
        groups.setdefault(w["games"], []).append(w["e"])
    return [{"games": g, "weeks": len(v), "avg_max": round(sum(v) / len(v), 2)} for g, v in sorted(groups.items())]


def shown_max(proj_weeks: list | None, season_max: float | None) -> float | None:
    """The PROJ MAX the site shows (draft list, card, player page): his weeks when he isn't out the whole week (the "on"
    values), leaving out weeks a known injury rules him out of. The season value (proj_max column: zero weeks counted)
    is for ranking and the bid guide only."""
    active = [w for w in (proj_weeks or []) if not (w.get("games") and w.get("plays") == 0)]
    if not active:
        return season_max
    return sum(w.get("e_on", w["e"]) for w in active) / len(active)

