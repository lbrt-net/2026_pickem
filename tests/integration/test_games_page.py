"""NBA Games page (games.view, 2026-12-13): a day's games with every player's fantasy points, owners and week bests;
a week's games and its top single games; a live game's players count as they stand, its teams by the shared rule."""
from datetime import date

from backend.fantasy_2026_27 import games, scoring
from backend.fantasy_2026_27.logic import player_points

from .conftest import A, B, S


def _fp(cur, pid, gid):
    cur.execute("SELECT * FROM nba_player_games WHERE player_id = %s AND game_id = %s", (pid, gid))
    return round(player_points(cur.fetchone(), scoring.league_rules(cur, S)), 1)


def test_day_lists_its_games_points_owners_and_week_bests(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    v = games.view(cur, S, day=date(2025, 10, 21))
    assert v["mode"] == "day" and [g["id"] for g in v["games"]] == ["g1"]
    g = v["games"][0]
    assert [t["team"] for t in g["teams"]] == ["BBB", "AAA"]  # away first
    assert all(t["fp"] is not None for t in g["teams"])
    by = {p["id"]: p for p in g["players"]}
    assert set(by) == {"pa1", "pb1", "pb2"}
    assert by["pa1"]["fp"] == _fp(cur, "pa1", "g1") and by["pa1"]["owner"] == A and by["pb2"]["owner"] == B
    assert by["pa1"]["best"] and by["pb1"]["best"]  # 30 > 10 (g2), 20 + 12 reb > 8 + 6 (g3)
    fps = [p["fp"] for p in g["players"]]
    assert fps == sorted(fps, reverse=True)


def test_week_lists_all_its_games_and_each_players_best_game(league):
    league.clock(date(2025, 10, 26))
    cur = league.cur
    v = games.view(cur, S, week_no=1)
    assert v["mode"] == "week" and {g["id"] for g in v["games"]} == {"g1", "g2", "g3"}
    top = v["week_top"]
    assert [t["fp"] for t in top] == sorted((t["fp"] for t in top), reverse=True)
    pa1 = next(t for t in top if t["id"] == "pa1")
    assert pa1["game_id"] == "g1" and pa1["fp"] == _fp(cur, "pa1", "g1") and pa1["opp"] == "BBB" and pa1["home"]
    assert len({t["id"] for t in top}) == len(top)  # one row per player


def test_a_live_game_counts_as_it_stands(league):
    league.clock(date(2025, 10, 22))
    cur = league.cur
    cur.execute("UPDATE nba_games SET status = 'live' WHERE game_id = 'g3'")
    cur.execute("INSERT INTO nba_live_state (game_id, status, period, clock, home_score, away_score) VALUES ('g3', 'live', 2, 'PT06M00.00S', 120, 118)")
    league.commit()
    v = games.view(cur, S, day=date(2025, 10, 22))
    g = v["games"][0]
    assert g["status"] == "live" and g["period"] == 2
    pb1 = next(p for p in g["players"] if p["id"] == "pb1")
    assert pb1["fp"] == _fp(cur, "pb1", "g3")
    assert all(t["fp"] is None and t["pace"] is not None for t in g["teams"])  # before the 4th: pace only, like Matchup
