"""NBA Games page (2026-12-13, commissioner: "a centralized hub to look at game level performances").

Version 1 (commissioner, 2026-12-13): one day at a time; 2026-12-14: a calendar of game counts per date (counts). Each
real NBA game of the day with each team's top 3 fantasy scorers
(live games as they stand, updated by the 30-second live pull) and a link to that game's own page, the fantasy box
score (`game`). Beside them the leader list, daily (the day's best single games) or weekly (the fantasy week that day
is in, each player's best game: MAX); paging the day moves both. Each leader: who he did it against, the date, his
owner, and how many games he played that week.

Reads only what the site already stores: nba_games + nba_live_state (scores, clock), nba_player_games (box scores —
the live pull writes them during games, the nightly job corrects them), each fantasy week's lineups (owners: the team
he counted for that week, `_owners`), the league's scoring rules. An NBA team's points use lineup.team_game_score, the same rule as Matchup.
"""
from datetime import date

from . import engine
from . import etch as etch_mod
from . import scoring as scoring_mod
from .lineup import _live_states, team_game_score
from .logic import player_points, score_breakdown
from .player_page import CATS, GROUPS, _dnp_text
from .weeks import week_for

TOP_N = 10      # the leader list, daily or weekly
GAME_TOP = 3    # each team's top fantasy scorers in a game on the day page

BOX = ("pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "blkd", "clutch_pts")
# not in the game at all (inactive, didn't dress, not with the team): the box score's short list under the table;
# a coach's-decision DNP (no reason) stays in the table (commissioner, 2026-12-13)
OUT_CODES = ("INACTIVE_", "DND_", "NWT_")


def _week_json(w: dict) -> dict:
    return {"week": w["week"], "label": w.get("label") or f"Week {w['week']}", "kind": w.get("kind"),
            "start": w["start"].isoformat(), "end": w["end"].isoformat()}


def _league(cur, scenario: str) -> dict:
    lg = engine.league(cur, scenario)
    rules = scoring_mod.league_rules(cur, scenario)
    owner = {}  # entity id (player id / NBA tricode) -> fantasy team id
    for team_id, entries in etch_mod.live_rosters(cur, scenario).items():
        for e in entries:
            owner[e["id"]] = team_id
    return {"season": lg["season"], "today": engine.as_of(lg), "weeks": engine.weeks_for_league(cur, lg), "rules": rules,
            "best_mode": {side: rules[side]["week"] == "best_game" for side in ("player", "team")}, "owner": owner}


def _owners(cur, scenario: str, L: dict, wk: dict | None) -> dict:
    """Entity id -> the fantasy team that had him in that fantasy week (commissioner, 2026-12-15: "show the team that
    had them historically via service time"): the week's lineups Matchup scores from (etch.week_lineups) — locked
    spots from the lock record, the same as Service Time, even if he's been traded or dropped since; in the week under
    way, roster players not locked yet. Nobody's lineup that week = no owner (a free agent then, or added after his
    lock). A week not begun yet, or a day in no fantasy week: today's roster."""
    if not wk or wk["start"] > L["today"]:
        return L["owner"]
    out = {}
    for (team_id, _), entries in etch_mod.week_lineups(cur, scenario, L["season"], [wk], L["today"]).items():
        for e in entries:
            if e["etched"] or e["id"] not in out:  # a locked spot wins
                out[e["id"]] = team_id
    return out


def _games(cur, season: str, a: date, b: date, game_id: str | None = None) -> list[dict]:
    cur.execute("""
        SELECT g.game_id, g.game_date, g.tipoff_utc, g.time_tbd, g.status, g.status_text, g.home_team, g.away_team,
               g.home_score, g.away_score
        FROM nba_games g
        WHERE g.season = %s AND g.game_type = 'regular' AND g.missing_since IS NULL
          AND (g.game_date BETWEEN %s AND %s OR g.game_id = %s)
        ORDER BY g.game_date, g.tipoff_utc NULLS LAST, g.game_id
    """, (season, a, b, game_id))
    return cur.fetchall()


def _score(cur, L: dict, games: list[dict]) -> tuple[dict, dict, dict]:
    """(scored, box, states): scored = game id -> {"players": [played rows], "teams": {tricode: {fp, pace}}} for games
    under way or final (live = so far); box = game id -> every box score row (DNPs too)."""
    rules = L["rules"]
    ids = [g["game_id"] for g in games]
    states = _live_states(cur, [g["game_id"] for g in games if g["status"] == "live"])
    box = {}
    if ids:
        cur.execute(f"""SELECT game_id, player_id, player_name, team, minutes, dnp_reason, {', '.join(BOX)}
                        FROM nba_player_games WHERE game_id = ANY(%s::text[])""", (ids,))
        for r in cur.fetchall():
            box.setdefault(r["game_id"], []).append(r)
    tx = scoring_mod.team_extras(cur, [g["game_id"] for g in games if g["status"] in ("live", "final")])
    scored = {}
    for g in games:
        if g["status"] not in ("live", "final"):
            continue
        rows = [{"id": r["player_id"], "name": r["player_name"], "team": r["team"], "min": round(r["minutes"]),
                 "fp": round(player_points(r, rules), 1)}
                for r in box.get(g["game_id"], []) if (r["minutes"] or 0) > 0]
        teams = {}
        if g["home_score"] is not None:
            for t in (g["away_team"], g["home_team"]):
                ts = team_game_score(cur, rules, g, t, tx.get((g["game_id"], t)), g["status"] == "live", states)
                teams[t] = {"fp": ts["pts"], "pace": ts["pace"], "cat": ts["breakdown"], "proj": ts["end"] is not None}
        scored[g["game_id"]] = {"players": rows, "teams": teams}
    return scored, box, states


def _bests(wk: dict | None, games: list[dict], scored: dict) -> tuple[dict, dict]:
    """Over the fantasy week: entity id -> (best points, its game id) (MAX; the first game reaching it is the one), and
    entity id -> games played (live counted; players and NBA teams)."""
    best, gp = {}, {}
    for g in games:
        if not wk or not (wk["start"] <= g["game_date"] <= wk["end"]):
            continue
        sc = scored.get(g["game_id"])
        if not sc:
            continue
        for p in sc["players"]:
            gp[p["id"]] = gp.get(p["id"], 0) + 1
            if p["id"] not in best or p["fp"] > best[p["id"]][0]:
                best[p["id"]] = (p["fp"], g["game_id"])
        for t, v in sc["teams"].items():
            gp[t] = gp.get(t, 0) + 1
            if v["fp"] is not None and (t not in best or v["fp"] > best[t][0]):
                best[t] = (v["fp"], g["game_id"])
    return best, gp


def _head(g: dict, states: dict) -> dict:
    st = states.get(g["game_id"]) or {}
    return {"id": g["game_id"], "date": g["game_date"].isoformat(),
            "tipoff": g["tipoff_utc"].isoformat() if g["tipoff_utc"] and not g["time_tbd"] else None,
            "status": g["status"], "status_text": g["status_text"], "period": st.get("period"), "clock": st.get("clock"),
            "teams": [{"team": g["away_team"], "score": g["away_score"]}, {"team": g["home_team"], "score": g["home_score"]}]}


def _leader(p: dict, g: dict, L: dict, gp: dict) -> dict:
    home = p["team"] == g["home_team"]
    return {"id": p["id"], "name": p["name"], "team": p["team"], "fp": p["fp"], "game_id": g["game_id"],
            "date": g["game_date"].isoformat(), "opp": g["away_team"] if home else g["home_team"], "home": home,
            "live": g["status"] == "live", "owner": L["owner"].get(p["id"]), "gp": gp.get(p["id"], 0),
            **({"kind": p["kind"], "pace": p["pace"]} if p.get("kind") else {})}


def _team_row(t: str, tv: dict | None) -> dict | None:
    """An NBA team as one of the game's / day's / week's rows (commissioner, 2026-12-14: teams count like players).
    2026-12-14 (commissioner): not there before the 4th quarter; in the 4th its projected end, in italics (pace = True),
    until the game is final."""
    if not tv or tv["fp"] is None:
        return None
    return {"id": t, "name": t, "team": t, "kind": "nba_team", "fp": round(tv["fp"], 1), "pace": bool(tv.get("proj"))}


def _counts(cur, season: str) -> dict:
    """Every date of the season -> how many NBA games are on it (the page's calendar; postponed / cancelled not counted)."""
    cur.execute("""SELECT game_date, COUNT(*) AS n FROM nba_games
                   WHERE season = %s AND game_type = 'regular' AND missing_since IS NULL AND status NOT IN ('postponed', 'cancelled')
                   GROUP BY game_date""", (season,))
    return {r["game_date"].isoformat(): r["n"] for r in cur.fetchall()}


def view(cur, scenario: str, day: date | None = None) -> dict:
    """One day's games (default the league's today), each team's top 3 in each; the day's and its fantasy week's
    leaders; game counts per date for the calendar."""
    L = _league(cur, scenario)
    d = day or L["today"]
    wk = week_for(L["weeks"], d)
    L["owner"] = _owners(cur, scenario, L, wk)
    a, b = (min(d, wk["start"]), max(d, wk["end"])) if wk else (d, d)
    all_games = _games(cur, L["season"], a, b)
    scored, _, states = _score(cur, L, all_games)
    best, gp = _bests(wk, all_games, scored)
    by_id = {g["game_id"]: g for g in all_games}

    out_games, day_rows = [], []
    for g in all_games:
        if g["game_date"] != d:
            continue
        players = sorted((scored.get(g["game_id"]) or {}).get("players", []), key=lambda p: (-p["fp"], p["name"] or ""))
        tscores = (scored.get(g["game_id"]) or {}).get("teams", {})
        for p in players + [r for r in (_team_row(t, tscores.get(t)) for t in (g["away_team"], g["home_team"])) if r]:
            day_rows.append(_leader(p, g, L, gp))
        head = _head(g, states)
        for side in head["teams"]:  # each team's top 3: its players and the NBA team itself (commissioner, 2026-12-14)
            t = side["team"]
            cand = [{"id": p["id"], "name": p["name"], "team": p["team"], "fp": p["fp"], "owner": L["owner"].get(p["id"]),
                     "best": bool(L["best_mode"]["player"] and best.get(p["id"], (None, None))[1] == g["game_id"])}
                    for p in players if p["team"] == t]
            tr = _team_row(t, tscores.get(t))
            if tr:
                cand.append({**tr, "owner": L["owner"].get(t),
                             "best": bool(L["best_mode"]["team"] and best.get(t, (None, None))[1] == g["game_id"])})
            side["top"] = sorted(cand, key=lambda x: (-x["fp"], x["name"] or ""))[:GAME_TOP]
        out_games.append(head)
    day_rows.sort(key=lambda x: (-x["fp"], x["name"] or ""))

    week_rows = []
    for eid, (fp, gid) in best.items():  # players and NBA teams (2026-12-14), each at his / its best game
        p = next((x for x in scored[gid]["players"] if x["id"] == eid), None) or _team_row(eid, scored[gid]["teams"].get(eid))
        if p:
            week_rows.append(_leader(p, by_id[gid], L, gp))
    week_rows.sort(key=lambda x: (-x["fp"], x["name"] or ""))

    return {"date": d.isoformat(), "today": L["today"].isoformat(), "week": _week_json(wk) if wk else None,
            "weeks": [_week_json(w) for w in L["weeks"]], "games": out_games, "counts": _counts(cur, L["season"]),
            "day_top": day_rows[:TOP_N], "week_top": week_rows[:TOP_N]}


def game(cur, scenario: str, game_id: str) -> dict:
    """One game's fantasy box score, per team (commissioner, 2026-12-13): the NBA team's own fantasy points by its
    scoring parts (cats: team_cats), every player who dressed with his fantasy points by category (cats: player
    cats, the player page's order), minutes, owner, whether it's his best game of the fantasy week so far, a DNP's
    reason; and the players not in the game at all (inactive, didn't dress, not with the team) as a short list."""
    L = _league(cur, scenario)
    cur.execute("SELECT game_date FROM nba_games WHERE game_id = %s AND game_type = 'regular'", (game_id,))
    row = cur.fetchone()
    if not row:
        raise LookupError("no such game")
    wk = week_for(L["weeks"], row["game_date"])
    L["owner"] = _owners(cur, scenario, L, wk)
    a, b = (wk["start"], wk["end"]) if wk else (row["game_date"], row["game_date"])
    all_games = _games(cur, L["season"], a, b, game_id)
    g = next(x for x in all_games if x["game_id"] == game_id)
    scored, box, states = _score(cur, L, all_games)
    best, _ = _bests(wk, all_games, scored)
    sc = scored.get(game_id) or {"players": [], "teams": {}}
    fp = {p["id"]: p["fp"] for p in sc["players"]}
    rules = L["rules"]
    order = {k: i for i, k in enumerate(CATS)}
    group = {k: grp for grp, ks in GROUPS.items() for k in ks}
    pcomp = sorted(rules["player"]["components"], key=lambda c: order.get(c["id"], len(order)))
    cats = [{"id": c["id"], "label": c["label"], "group": group.get(c["id"])} for c in pcomp]
    team_cats = [{"id": c["id"], "label": c["label"]} for c in rules["team"]["components"]]
    r1 = lambda bd: {k: round(v, 1) for k, v in bd.items()}

    def is_best(eid):
        return bool(L["best_mode"]["team" if eid in (g["home_team"], g["away_team"]) else "player"]
                    and eid in fp | sc["teams"] and best.get(eid, (None, None))[1] == game_id)

    head = _head(g, states)
    for side in head["teams"]:
        t = side["team"]
        tv = sc["teams"].get(t, {})
        side.update(fp=tv.get("fp"), pace=tv.get("pace"), proj=bool(tv.get("proj")), owner=L["owner"].get(t), best=is_best(t) and tv.get("fp") is not None,
                    cat=r1(tv["cat"]) if tv.get("cat") else None)
        rows, out = [], []
        for r in box.get(game_id, []):
            if r["team"] != t:
                continue
            played = (r["minutes"] or 0) > 0
            why = str(r["dnp_reason"] or "")
            if not played and why.startswith(OUT_CODES):
                out.append({"id": r["player_id"], "name": r["player_name"], "owner": L["owner"].get(r["player_id"]),
                            "why": _dnp_text(why)})
                continue
            rows.append({"id": r["player_id"], "name": r["player_name"], "owner": L["owner"].get(r["player_id"]),
                         "min": round(r["minutes"]) if played else None,
                         "fp": fp.get(r["player_id"]), "best": played and is_best(r["player_id"]),
                         "cat": r1(score_breakdown(r, rules)) if played else None,
                         "dnp": None if played else (_dnp_text(r["dnp_reason"]) if g["status"] == "final" or r["dnp_reason"] else None)})
        rows.sort(key=lambda p: (p["fp"] is None, -(p["fp"] or 0), -(p["min"] or 0), p["name"] or ""))
        out.sort(key=lambda p: (p["owner"] is None, p["name"] or ""))
        side["players"], side["out"] = rows, out
    return {**head, "today": L["today"].isoformat(), "week": _week_json(wk) if wk else None,
            "cats": cats, "team_cats": team_cats}
