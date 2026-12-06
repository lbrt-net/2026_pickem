"""Win chance plays out each week's real shape (2026-12-05): a team needing 38+ in its last game, when about a fifth
of its games score that (holding the other team under 100 = +30), is near a fifth, not under 1%."""
from backend.fantasy_2026_27 import winprob


def test_a_long_upper_tail_counts():
    games = [20.0] * 78 + [45.0] * 22          # 22% of its games reach 38.5
    q = [max(27.0, games[int((j + 0.5) / 100 * len(games))]) for j in range(100)]
    p = winprob.formula([(144.0, 0.0, None), (28.7, 16.0, q)], [(182.5, 0.0, None)])
    assert 0.18 < p < 0.26


def test_without_quantiles_still_normal():
    assert winprob.formula([(10.0, 4.0)], [(10.0, 4.0)]) == 0.5
