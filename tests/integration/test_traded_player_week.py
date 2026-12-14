"""A player traded mid-week (2026-12-13: Porter Jr. BKN → NOP, his NOP game missing from his week while every page still
had him on BKN). His week = the games he played for his old team + his new team's from his first game for it, before
and after the team move (truth.sync), and the live pull's trade check (truth.traded_in) sees the new team at once."""
from datetime import date

from backend.fantasy_2026_27 import lineup, truth
from tests.integration.conftest import A, S


def _pa1(cur):
    return next(e for e in lineup.week_view(cur, S, A, 1)["entries"] if e["id"] == "pa1")


def test_traded_player_keeps_old_games_and_gets_new_teams(league):
    cur = league.cur
    # pa1 (AAA) played g1 10/21 and g2 10/23 for AAA; traded to CCC, he plays CCC's 10/25 game (g4);
    # AAA's 10/25 game (g5) and CCC's 10/22 game (g3, before he joined) aren't his
    cur.execute("""INSERT INTO nba_games (game_id, season, game_type, game_date, status, home_team, away_team, home_score, away_score)
                   VALUES ('g4', '2025-26', 'regular', %s, 'final', 'CCC', 'BBB', 101, 99),
                          ('g5', '2025-26', 'regular', %s, 'final', 'AAA', 'BBB', 90, 95)""", (date(2025, 10, 25), date(2025, 10, 25)))
    cur.execute("""INSERT INTO nba_player_games (game_id, player_id, season, player_name, team, starter, minutes, pts, fgm, fga)
                   VALUES ('g4', 'pa1', '2025-26', 'pa1', 'CCC', TRUE, 30, 50, 25, 25)""")
    cur.execute("""INSERT INTO fantasy_pool (season, player_id, name, nba_team, position, source)
                   VALUES ('2025-26', 'pa1', 'Alpha One', 'AAA', 'G', 'manual')""")
    cur.execute("UPDATE fantasy_leagues SET sim_date = %s WHERE scenario = %s", (date(2025, 10, 26), S))
    league.commit()

    assert truth.traded_in(cur, ["g4"]) and not truth.traded_in(cur, ["g1", "g5"])
    before = _pa1(cur)                               # his NBA team still reads AAA (the lag Porter Jr. hit)
    assert before["nba_team"] == "AAA"
    seen = [(g["date"], g["opp"], g["team"], g["points"]) for g in before["games"]]
    assert [s[:3] for s in seen] == [("2025-10-21", "BBB", "AAA"), ("2025-10-23", "CCC", "AAA"), ("2025-10-25", "BBB", "CCC")]
    assert before["week_score"] == max(s[3] for s in seen) == seen[2][3]   # the new team's game counts (his best)

    assert truth.sync(cur)["teams"] == 1             # the move (startup / nightly / live pull)
    league.commit()
    assert not truth.traded_in(cur, ["g4"])
    after = _pa1(cur)
    assert after["nba_team"] == "CCC"
    assert [(g["date"], g["opp"], g["team"], g["points"]) for g in after["games"]] == seen
    assert after["week_score"] == before["week_score"]


def test_untraded_players_keep_their_teams_games(league):
    cur = league.cur
    cur.execute("UPDATE fantasy_leagues SET sim_date = %s WHERE scenario = %s", (date(2025, 10, 26), S))
    league.commit()
    pb1 = next(e for e in lineup.week_view(cur, S, A, 1)["entries"] if e["id"] == "pb1")
    assert [(g["date"], g["team"]) for g in pb1["games"]] == [("2025-10-21", "BBB"), ("2025-10-22", "BBB")]


def test_listed_for_a_new_team_without_playing_moves_him(league):
    """2026-12-13, commissioner: he's on his new team as soon as a box score lists him for it (Mann listed for NOP,
    0 minutes; two-way players listed inactive) — no minutes needed."""
    cur = league.cur
    cur.execute("""INSERT INTO nba_games (game_id, season, game_type, game_date, status, home_team, away_team, home_score, away_score)
                   VALUES ('g4', '2025-26', 'regular', %s, 'final', 'CCC', 'BBB', 101, 99)""", (date(2025, 10, 25),))
    cur.execute("""INSERT INTO nba_player_games (game_id, player_id, season, player_name, team, starter, minutes, pts, dnp_reason)
                   VALUES ('g4', 'pb1', '2025-26', 'pb1', 'CCC', FALSE, 0, 0, 'INACTIVE_GLEAGUE_TWOWAY')""")
    cur.execute("""INSERT INTO fantasy_pool (season, player_id, name, nba_team, position, source)
                   VALUES ('2025-26', 'pb1', 'Beta One', 'BBB', 'C', 'manual')""")
    cur.execute("UPDATE fantasy_leagues SET sim_date = %s WHERE scenario = %s", (date(2025, 10, 26), S))
    league.commit()
    assert truth.traded_in(cur, ["g4"])
    pb1 = next(e for e in lineup.week_view(cur, S, A, 1)["entries"] if e["id"] == "pb1")
    assert [(g["date"], g["team"]) for g in pb1["games"]] == [("2025-10-21", "BBB"), ("2025-10-22", "BBB"), ("2025-10-25", "CCC")]
    assert truth.sync(cur)["teams"] == 1
    league.commit()
    cur.execute("SELECT nba_team FROM fantasy_players WHERE id = 'pb1'")
    assert cur.fetchone()["nba_team"] == "CCC"
