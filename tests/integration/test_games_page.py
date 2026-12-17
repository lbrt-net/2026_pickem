"""NBA Games page, version 1 (games.py, commissioner 2026-12-13): one day at a time — each game with each team's top 3
fantasy scorers; the leader list daily (the day) or weekly (the fantasy week the day is in, each player's MAX) with opponent,
date, owner and games played; each game's own fantasy box score; a live game counts as it stands."""
from datetime import date

from backend.fantasy_2026_27 import games, scoring
from backend.fantasy_2026_27.logic import player_points

from .conftest import A, B, S


def _fp(cur, pid, gid):
    cur.execute("SELECT * FROM nba_player_games WHERE player_id = %s AND game_id = %s", (pid, gid))
    return round(player_points(cur.fetchone(), scoring.league_rules(cur, S)), 1)


def test_day_shows_each_games_top_three_and_both_leader_lists(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    v = games.view(cur, S, day=date(2025, 10, 21))
    assert v["date"] == "2025-10-21" and v["week"]["week"] == 1 and [g["id"] for g in v["games"]] == ["g1"]
    g = v["games"][0]
    assert [t["team"] for t in g["teams"]] == ["BBB", "AAA"]  # away first
    # each team's own top 3 — its players and the NBA team itself (2026-12-14) — highest first
    assert [{p["id"] for p in t["top"]} for t in g["teams"]] == [{"pb1", "pb2", "BBB"}, {"pa1", "AAA"}]
    box = {t["team"]: t["fp"] for t in games.game(cur, S, "g1")["teams"]}
    tm = {p["id"]: p for t in g["teams"] for p in t["top"] if p.get("kind") == "nba_team"}
    assert tm["AAA"]["fp"] == round(box["AAA"], 1) and tm["BBB"]["fp"] == round(box["BBB"], 1) and not tm["AAA"]["pace"]
    assert all([p["fp"] for p in t["top"]] == sorted((p["fp"] for p in t["top"]), reverse=True) for t in g["teams"])
    by = {p["id"]: p for t in g["teams"] for p in t["top"]}
    assert by["pa1"]["fp"] == _fp(cur, "pa1", "g1") and by["pa1"]["owner"] == A and by["pa1"]["best"]
    # daily = the day's games only; weekly = the whole fantasy week (g1–g3), one row per player at his best game
    assert {r["game_id"] for r in v["day_top"]} == {"g1"}
    assert {r["game_id"] for r in v["week_top"]} == {"g1", "g2", "g3"}
    wk = {r["id"]: r for r in v["week_top"]}
    assert len(wk) == len(v["week_top"])
    assert wk["pa1"]["game_id"] == "g1" and wk["pa1"]["opp"] == "BBB" and wk["pa1"]["home"] and wk["pa1"]["gp"] == 2
    assert wk["pa1"]["date"] == "2025-10-21" and wk["pa1"]["owner"] == A and wk["pb2"]["owner"] == B
    assert [r["fp"] for r in v["week_top"]] == sorted((r["fp"] for r in v["week_top"]), reverse=True)
    # the leaders count NBA teams like players (2026-12-14): the day's teams at their game, the week's at their best game
    day_tm = {r["id"]: r for r in v["day_top"] if r.get("kind") == "nba_team"}
    assert set(day_tm) == {"AAA", "BBB"} and day_tm["AAA"]["fp"] == tm["AAA"]["fp"] and day_tm["AAA"]["opp"] == "BBB"
    wk_tm = {r["id"]: r for r in v["week_top"] if r.get("kind") == "nba_team"}
    assert set(wk_tm) == {"AAA", "BBB", "CCC"} and wk_tm["AAA"]["gp"] == 2 and wk_tm["CCC"]["gp"] == 2


def test_paging_the_day_moves_the_week(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    assert games.view(cur, S, day=date(2025, 10, 26))["week"]["week"] == 1
    nxt = games.view(cur, S, day=date(2025, 10, 27))
    assert nxt["week"]["week"] == 2 and nxt["week_top"] == []  # nothing played in week 2 yet


def test_calendar_counts_games_per_date(league):
    """2026-12-14: the calendar shows each date's number of NBA games (none = no entry)."""
    league.clock(date(2025, 10, 26))
    v = games.view(league.cur, S, day=date(2025, 10, 21))
    assert v["counts"]["2025-10-21"] == 1 and v["counts"]["2025-10-22"] == 1 and v["counts"]["2025-10-23"] == 1
    assert "2025-10-24" not in v["counts"]


def test_game_page_is_the_fantasy_box_score(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    # two AAA players who didn't play: one inactive (not in the game at all), one a coach's decision
    for pid, why in (("zz_inactive", "INACTIVE_INJURY"), ("zz_cd", None)):
        cur.execute("""INSERT INTO nba_player_games (game_id, player_id, season, player_name, team, starter, minutes, dnp_reason)
                       VALUES ('g1', %s, '2025-26', %s, 'AAA', FALSE, 0, %s)""", (pid, pid, why))
    league.commit()
    g = games.game(cur, S, "g1")
    assert [t["team"] for t in g["teams"]] == ["BBB", "AAA"] and all(t["fp"] is not None for t in g["teams"])
    # fantasy columns: the league's player scoring categories and the NBA team's own parts
    rules = scoring.league_rules(cur, S)
    assert {c["id"] for c in g["cats"]} == {c["id"] for c in rules["player"]["components"]}
    assert [c["id"] for c in g["team_cats"]] == [c["id"] for c in rules["team"]["components"]]
    assert all(abs(sum(t["cat"].values()) - t["fp"]) < 0.2 for t in g["teams"])
    aaa = {p["id"]: p for p in g["teams"][1]["players"]}
    assert aaa["pa1"]["fp"] == _fp(cur, "pa1", "g1") and aaa["pa1"]["min"] == 30
    assert abs(sum(aaa["pa1"]["cat"].values()) - aaa["pa1"]["fp"]) < 0.2
    assert aaa["pa1"]["owner"] == A and aaa["pa1"]["best"]
    # the coach's decision stays in the table; the inactive player is only in the short list
    assert aaa["zz_cd"]["min"] is None and aaa["zz_cd"]["dnp"] and "zz_inactive" not in aaa
    assert g["teams"][1]["out"] == [{"id": "zz_inactive", "name": "zz_inactive", "owner": None, "why": "Injury"}]


def test_a_live_game_counts_as_it_stands(league):
    league.clock(date(2025, 10, 22))
    cur = league.cur
    cur.execute("UPDATE nba_games SET status = 'live' WHERE game_id = 'g3'")
    cur.execute("INSERT INTO nba_live_state (game_id, status, period, clock, home_score, away_score) VALUES ('g3', 'live', 2, 'PT06M00.00S', 120, 118)")
    league.commit()
    v = games.view(cur, S, day=date(2025, 10, 22))
    g = v["games"][0]
    assert g["status"] == "live" and g["period"] == 2
    assert next(p for t in g["teams"] for p in t["top"] if p["id"] == "pb1")["fp"] == _fp(cur, "pb1", "g3")
    assert all(r["live"] for r in v["day_top"])
    box = games.game(cur, S, "g3")
    assert all(t["fp"] is None and t["pace"] is not None for t in box["teams"])  # before the 4th: pace only, like Matchup
    # 2026-12-14 (commissioner): no NBA team rows before the 4th quarter — not in a game's top 3, not in the leaders
    assert not any(p.get("kind") == "nba_team" for t in g["teams"] for p in t["top"])
    assert not any(r.get("kind") == "nba_team" and r["game_id"] == "g3" for r in v["day_top"] + v["week_top"])
    # in the 4th: its projected end, still in italics (2026-12-14); the box score marks it projected too
    cur.execute("UPDATE nba_live_state SET period = 4 WHERE game_id = 'g3'")
    league.commit()
    v = games.view(cur, S, day=date(2025, 10, 22))
    tm = [p for t in v["games"][0]["teams"] for p in t["top"] if p.get("kind") == "nba_team"]
    assert tm and all(p["pace"] for p in tm)
    assert all(r["pace"] for r in v["day_top"] if r.get("kind") == "nba_team")
    assert all(t["fp"] is not None and t["proj"] for t in games.game(cur, S, "g3")["teams"])


def test_owner_is_the_team_that_had_him_that_week(league):
    """2026-12-15 (commissioner: "show the team that had them historically via service time"): a game's owners are the
    week's lineups (the lock record = Service Time), not today's roster. pa1 locks into A's week 1 at g1 and is traded
    to B that day: week 1's games and box scores still show A; his week-2 game shows B."""
    from backend.fantasy_2026_27 import trades
    cur = league.cur
    from tests.integration.conftest import fill_positions
    cur.execute("UPDATE fantasy_drafts SET status = 'complete' WHERE scenario = %s", (S,))
    fill_positions(cur)
    league.commit()
    league.clock(date(2025, 10, 21))                    # g1: AAA and BBB play, pa1 locks into A's week 1, pb2 into B's
    ids = {}
    for t in (A, B):
        cur.execute("SELECT owner_user_id FROM fantasy_teams WHERE id = %s", (t,))
        ids[t] = {"discord_id": cur.fetchone()["owner_user_id"]}
    tid = trades.propose(cur, S, ids[A], A, B, ["pa1"], ["pb2"], [])
    trades.respond(cur, S, ids[B], tid, "accept")
    trades.decide(cur, S, {"is_admin": True, "discord_id": "admin"}, tid, True)
    cur.execute("""INSERT INTO nba_games (game_id, season, game_type, game_date, status, home_team, away_team, home_score, away_score)
                   VALUES ('g4', '2025-26', 'regular', '2025-10-29', 'final', 'AAA', 'CCC', 101, 99)""")
    cur.execute("""INSERT INTO nba_player_games (game_id, player_id, season, player_name, team, starter, minutes, pts, dreb, ast, fgm, fga)
                   VALUES ('g4', 'pa1', '2025-26', 'pa1', 'AAA', TRUE, 30, 22, 4, 4, 11, 11)""")
    league.commit()
    league.clock(date(2025, 10, 29))                    # week 2 under way; today pa1 is B's, pb2 is A's
    v = games.view(cur, S, day=date(2025, 10, 23))      # g2: pa1 plays again after the trade, still week 1
    top = {p["id"]: p for g in v["games"] for t in g["teams"] for p in t["top"]}
    wk = {r["id"]: r for r in v["week_top"]}
    assert top["pa1"]["owner"] == A and wk["pa1"]["owner"] == A and wk["pb2"]["owner"] == B
    box = {p["id"]: p for t in games.game(cur, S, "g1")["teams"] for p in t["players"]}
    assert box["pa1"]["owner"] == A and box["pb2"]["owner"] == B
    w2 = games.view(cur, S, day=date(2025, 10, 29))
    assert {r["id"]: r["owner"] for r in w2["day_top"]}["pa1"] == B
