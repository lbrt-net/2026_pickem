"""An NBA team's fantasy points in one game (lineup.team_game_score, 2026-12-13): the one rule Matchup and NBA Games
both use. Final = its score; live before the 4th quarter = no score, only its pace; live from the 4th = its projected end."""
from backend.fantasy_2026_27 import scoring
from backend.fantasy_2026_27.lineup import team_game_score

RULES = scoring.DEFAULT_RULES
G = {"game_id": "g", "home_team": "AAA", "away_team": "BBB", "home_score": 110, "away_score": 100}


def _total(mine, theirs):
    return scoring.score_game(RULES["team"], scoring.team_line(mine, theirs))["total"]


def test_final_counts_its_score():
    ts = team_game_score(None, RULES, G, "AAA", None, False, {})
    assert ts["pts"] == _total(110, 100) and ts["pace"] is None and ts["end"] is None
    assert team_game_score(None, RULES, G, "BBB", None, False, {})["pts"] == _total(100, 110)


def test_live_before_the_fourth_is_pace_only():
    states = {"g": {"period": 2, "clock": "PT06M00.00S"}}  # 18 of 48 minutes played
    ts = team_game_score(None, RULES, G, "AAA", None, True, states)
    frac = 18 / 48
    assert ts["pts"] is None
    assert ts["pace"] == _total(round(110 / frac), round(100 / frac))
    assert ts["lines"]["counts"] is False


def test_live_from_the_fourth_counts_at_its_projected_end():
    states = {"g": {"period": 4, "clock": "PT06M00.00S"}}  # 42 of 48
    ts = team_game_score(None, RULES, G, "AAA", None, True, states)
    frac = 42 / 48
    assert ts["pts"] == ts["end"] == _total(round(110 / frac), round(100 / frac))
    assert ts["lines"]["counts"] is True
