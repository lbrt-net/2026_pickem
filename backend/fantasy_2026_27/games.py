"""NBA Games page (2026-12-13, commissioner: "a centralized hub to look at game level performances"): the real NBA
games of one day or one fantasy week, each with every player's fantasy points in it (live games as they stand,
updated by the 30-second live pull), who owns him, and whether it's his best game of the fantasy week so far; plus the
week's top single games (MAX).

Reads only what the site already stores: nba_games + nba_live_state (scores, clock), nba_player_games (box scores —
the live pull writes them during games, the nightly job corrects them), fantasy_rosters (owners, DATA.md), the league's
scoring rules. An NBA team's points use lineup.team_game_score, the same rule as Matchup.
"""
from datetime import date

from . import engine
from . import etch as etch_mod
from . import scoring as scoring_mod
from .lineup import _live_states, team_game_score
from .logic import player_points
from .weeks import week_for

TOP_WEEK = 25  # the week's top single games listed

BOX = ("pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "blkd", "clutch_pts")


def _week_json(w: dict) -> dict:
    return {"week": w["week"], "label": w.get("label") or f"Week {w['week']}", "kind": w.get("kind"),
            "start": w["start"].isoformat(), "end": w["end"].isoformat()}


def view(cur, scenario: str, day: date | None = None, week_no: int | None = None) -> dict:
    """One day's games (day, default the league's today) or one fantasy week's (week_no)."""
    lg = engine.league(cur, scenario)
    season, today = lg["season"], engine.as_of(lg)
    weeks = engine.weeks_for_league(cur, lg)
    if week_no is not None:
        wk = next((w for w in weeks if w["week"] == week_no), None)
        if not wk:
            raise ValueError("no such week")
        start, end, mode = wk["start"], wk["end"], "week"
    else:
        d = day or today
        wk = week_for(weeks, d)
        start = end = d
        mode = "day"
    rules = scoring_mod.league_rules(cur, scenario)
    best_mode = {side: rules[side]["week"] == "best_game" for side in ("player", "team")}

    # every regular-season game of the fantasy week (the week's bests need all of it), the asked-for range among them
    w_start, w_end = (wk["start"], wk["end"]) if wk else (start, end)
    cur.execute("""
        SELECT g.game_id, g.game_date, g.tipoff_utc, g.time_tbd, g.status, g.status_text, g.home_team, g.away_team,
               g.home_score, g.away_score
        FROM nba_games g
        WHERE g.season = %s AND g.game_type = 'regular' AND g.missing_since IS NULL AND g.game_date BETWEEN %s AND %s
        ORDER BY g.game_date, g.tipoff_utc NULLS LAST, g.game_id
    """, (season, min(start, w_start), max(end, w_end)))
    all_games = cur.fetchall()
    ids = [g["game_id"] for g in all_games]
    live_ids = [g["game_id"] for g in all_games if g["status"] == "live"]
    states = _live_states(cur, live_ids)
    box = {}
    if ids:
        cur.execute(f"""SELECT game_id, player_id, player_name, team, minutes, dnp_reason, {', '.join(BOX)}
                        FROM nba_player_games WHERE game_id = ANY(%s::text[])""", (ids,))
        for r in cur.fetchall():
            box.setdefault(r["game_id"], []).append(r)
    tx = scoring_mod.team_extras(cur, [g["game_id"] for g in all_games if g["status"] in ("live", "final")])

    owner, owned_by_team = {}, {}  # entity id -> fantasy team id; NBA tricode -> owned entities on it
    for team_id, entries in etch_mod.live_rosters(cur, scenario).items():
        for e in entries:
            owner[e["id"]] = team_id
            if e["kind"] == "player" and e["nba_team"]:
                owned_by_team.setdefault(e["nba_team"], []).append(e)

    # each game's points: players with minutes (live = so far), NBA teams by team_game_score
    scored = {}  # game id -> {"players": [...], "teams": {tricode: {...}}}
    for g in all_games:
        st = g["status"]
        if st not in ("live", "final"):
            continue
        live_now = st == "live"
        rows = []
        for r in box.get(g["game_id"], []):
            played = (r["minutes"] or 0) > 0
            if not played and r["player_id"] not in owner:
                continue
            rows.append({"id": r["player_id"], "name": r["player_name"], "team": r["team"],
                         "min": round(r["minutes"]) if played else 0,
                         "fp": round(player_points(r, rules), 1) if played else None,
                         "pts": r["pts"], "reb": (r["oreb"] or 0) + (r["dreb"] or 0), "ast": r["ast"],
                         "out": not played and st == "final"})
        teams = {}
        if g["home_score"] is not None:
            for t in (g["away_team"], g["home_team"]):
                ts = team_game_score(cur, rules, g, t, tx.get((g["game_id"], t)), live_now, states)
                teams[t] = {"fp": ts["pts"], "pace": ts["pace"]}
        scored[g["game_id"]] = {"players": rows, "teams": teams}

    # his best game of the fantasy week so far (MAX): the first game reaching it is the one marked
    best, team_ids = {}, set()  # entity id -> (fp, game id); the NBA teams among them
    for g in all_games:
        if wk and not (wk["start"] <= g["game_date"] <= wk["end"]):
            continue
        sc = scored.get(g["game_id"])
        if not sc:
            continue
        for p in sc["players"]:
            if p["fp"] is not None and (p["id"] not in best or p["fp"] > best[p["id"]][0]):
                best[p["id"]] = (p["fp"], g["game_id"])
        for t, v in sc["teams"].items():
            team_ids.add(t)
            if v["fp"] is not None and (t not in best or v["fp"] > best[t][0]):
                best[t] = (v["fp"], g["game_id"])

    out_games = []
    by_id = {g["game_id"]: g for g in all_games}
    for g in all_games:
        if not (start <= g["game_date"] <= end):
            continue
        st = states.get(g["game_id"]) or {}
        sc = scored.get(g["game_id"])
        sides = []
        for t, score in ((g["away_team"], g["away_score"]), (g["home_team"], g["home_score"])):
            tv = (sc or {}).get("teams", {}).get(t, {})
            sides.append({"team": t, "score": score, "fp": tv.get("fp"), "pace": tv.get("pace"), "owner": owner.get(t),
                          "best": bool(best_mode["team"] and tv.get("fp") is not None and best.get(t, (None, None))[1] == g["game_id"])})
        if sc:
            players = [{**p, "owner": owner.get(p["id"]),
                        "best": bool(best_mode["player"] and p["fp"] is not None and best.get(p["id"], (None, None))[1] == g["game_id"])}
                       for p in sc["players"]]
        else:  # not started (or postponed): the owned players on either team, no numbers yet
            players = [{"id": e["id"], "name": e["name"], "team": t, "min": None, "fp": None, "pts": None, "reb": None,
                        "ast": None, "out": False, "owner": owner.get(e["id"]), "best": False}
                       for t in (g["away_team"], g["home_team"]) for e in owned_by_team.get(t, [])]
        players.sort(key=lambda p: (p["fp"] is None, -(p["fp"] or 0), p["name"] or ""))
        out_games.append({
            "id": g["game_id"], "date": g["game_date"].isoformat(),
            "tipoff": g["tipoff_utc"].isoformat() if g["tipoff_utc"] and not g["time_tbd"] else None,
            "status": g["status"], "status_text": g["status_text"],
            "period": st.get("period"), "clock": st.get("clock"),
            "teams": sides, "players": players})

    # the week's top single games (MAX): each player's best game, highest first
    top = []
    for pid, (fp, gid) in best.items():
        if pid in team_ids:
            continue
        g = by_id[gid]
        p = next(x for x in scored[gid]["players"] if x["id"] == pid)
        home = p["team"] == g["home_team"]
        top.append({"id": pid, "name": p["name"], "team": p["team"], "fp": fp, "game_id": gid,
                    "date": g["game_date"].isoformat(), "opp": g["away_team"] if home else g["home_team"], "home": home,
                    "live": g["status"] == "live", "pts": p["pts"], "reb": p["reb"], "ast": p["ast"],
                    "owner": owner.get(pid)})
    top.sort(key=lambda x: (-x["fp"], x["name"] or ""))

    return {"mode": mode, "date": start.isoformat() if mode == "day" else None, "start": start.isoformat(),
            "end": end.isoformat(), "today": today.isoformat(), "week": _week_json(wk) if wk else None,
            "weeks": [_week_json(w) for w in weeks], "best_game": best_mode["player"],
            "games": out_games, "week_top": top[:TOP_WEEK]}
