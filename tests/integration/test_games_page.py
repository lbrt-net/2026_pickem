"""NBA Games page, version 1 (games.py, commissioner 2026-12-13): one day at a time — each game with its top 3 fantasy
scorers; the leader list daily (the day) or weekly (the fantasy week the day is in, each player's MAX) with opponent,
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
    assert len(g["top"]) == 3 and [p["fp"] for p in g["top"]] == sorted((p["fp"] for p in g["top"]), reverse=True)
    by = {p["id"]: p for p in g["top"]}
    assert by["pa1"]["fp"] == _fp(cur, "pa1", "g1") and by["pa1"]["owner"] == A and by["pa1"]["best"]
    # daily = the day's games only; weekly = the whole fantasy week (g1–g3), one row per player at his best game
    assert {r["game_id"] for r in v["day_top"]} == {"g1"}
    assert {r["game_id"] for r in v["week_top"]} == {"g1", "g2", "g3"}
    wk = {r["id"]: r for r in v["week_top"]}
    assert len(wk) == len(v["week_top"])
    assert wk["pa1"]["game_id"] == "g1" and wk["pa1"]["opp"] == "BBB" and wk["pa1"]["home"] and wk["pa1"]["gp"] == 2
    assert wk["pa1"]["date"] == "2025-10-21" and wk["pa1"]["owner"] == A and wk["pb2"]["owner"] == B
    assert [r["fp"] for r in v["week_top"]] == sorted((r["fp"] for r in v["week_top"]), reverse=True)


def test_paging_the_day_moves_the_week(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    assert games.view(cur, S, day=date(2025, 10, 26))["week"]["week"] == 1
    nxt = games.view(cur, S, day=date(2025, 10, 27))
    assert nxt["week"]["week"] == 2 and nxt["week_top"] == []  # nothing played in week 2 yet


def test_game_page_is_the_fantasy_box_score(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    g = games.game(cur, S, "g1")
    assert [t["team"] for t in g["teams"]] == ["BBB", "AAA"] and all(t["fp"] is not None for t in g["teams"])
    aaa = {p["id"]: p for p in g["teams"][1]["players"]}
    assert aaa["pa1"]["fp"] == _fp(cur, "pa1", "g1") and aaa["pa1"]["pts"] == 30 and aaa["pa1"]["min"] == 30
    assert aaa["pa1"]["owner"] == A and aaa["pa1"]["best"]


def test_a_live_game_counts_as_it_stands(league):
    league.clock(date(2025, 10, 22))
    cur = league.cur
    cur.execute("UPDATE nba_games SET status = 'live' WHERE game_id = 'g3'")
    cur.execute("INSERT INTO nba_live_state (game_id, status, period, clock, home_score, away_score) VALUES ('g3', 'live', 2, 'PT06M00.00S', 120, 118)")
    league.commit()
    v = games.view(cur, S, day=date(2025, 10, 22))
    g = v["games"][0]
    assert g["status"] == "live" and g["period"] == 2
    assert next(p for p in g["top"] if p["id"] == "pb1")["fp"] == _fp(cur, "pb1", "g3")
    assert all(r["live"] for r in v["day_top"])
    box = games.game(cur, S, "g3")
    assert all(t["fp"] is None and t["pace"] is not None for t in box["teams"])  # before the 4th: pace only, like Matchup
