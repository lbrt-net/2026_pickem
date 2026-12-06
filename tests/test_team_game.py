"""The TEAM game model (team_game.py, 2026-12-05) against the real games: for every team-season 2021-22 → 2025-26
(all 7 stats official), centred on its own averages, the model's share of games scoring 30+ / 35+ / 38.5+ matches the
real share (18.2% / 10.8% / 5.4%). Components drawn independently instead read 16.9% / 7.6% / 2.4% — the bug.
Counts never go negative and no draw scores negative points."""
import json
from pathlib import Path

import numpy as np

from backend.fantasy_2026_27 import scoring, team_game as tg

SIDE = scoring.DEFAULT_RULES["team"]
TS = json.loads((Path(__file__).parent / "team_seasons_2021_26.json").read_text())["team_seasons"]


def _shares(z_for):
    games = sum(t["games"] for t in TS)
    model = {c: 0.0 for c in (30, 35, 38.5)}
    real = {30: sum(t["real_30"] for t in TS), 35: sum(t["real_35"] for t in TS), 38.5: sum(t["real_38_5"] for t in TS)}
    for i, t in enumerate(TS):
        fp = tg.score(SIDE, tg.draw(t["mean"], z_for(i)))
        for c in model:
            model[c] += (fp >= c).mean() * t["games"]
    return {c: model[c] / games for c in model}, {c: real[c] / games for c in real}


def test_tail_matches_the_real_games():
    model, real = _shares(lambda i: tg.normal_scores(4000, seed=100 + i))
    assert abs(model[30] - real[30]) < 0.007
    assert abs(model[35] - real[35]) < 0.006
    assert abs(model[38.5] - real[38.5]) < 0.005


def test_independent_components_miss_the_tail():
    model, real = _shares(lambda i: np.random.default_rng(10 ** 6 + i).standard_normal((4000, len(tg.STATS))))
    assert model[38.5] < 0.6 * real[38.5]


def test_never_negative():
    z = tg.normal_scores(20000, seed=7)
    tiny = {"pts": 90.0, "pts_allowed": 95.0, "fb_pts_allowed": 1.0, "paint_pts_allowed": 3.0, "tov_forced": 1.0,
            "shot_clock_forced": 0.05, "dreb_margin": 0.0}
    for share in (1.0, 0.1):
        x = tg.draw(tiny, z, share=share)
        assert all(x[k].min() >= 0 for k in tg.STATS if k not in tg.SIGNED)
        assert (x["paint_pts_allowed"] % 2 == 0).all()
        assert tg.score(SIDE, x).min() >= 0


def test_vectorized_score_is_the_rules():
    x = tg.draw(tg.LEAGUE_MEAN, tg.normal_scores(500, seed=3))
    fast = tg.score(SIDE, x)
    slow = [scoring.points(SIDE, {k: float(v[i]) for k, v in x.items()}) for i in range(500)]
    assert np.allclose(fast, slow)


def test_a_game_at_the_buzzer_is_its_score():
    now = {"pts": 105, "pts_allowed": 97, "fb_pts_allowed": 9, "paint_pts_allowed": 36, "tov_forced": 16,
           "shot_clock_forced": 1, "dreb_margin": 11}
    rest = tg.draw(tg.LEAGUE_MEAN, tg.normal_scores(100, seed=1), share=0.0)
    fp = tg.score(SIDE, tg.add(now, rest))
    assert np.allclose(fp, scoring.points(SIDE, {**now, "margin": 8}))


def test_recap_reads_a_teams_frozen_week():
    from backend.fantasy_2026_27.snapshots import proj_for
    assert proj_for(20.0, 11.0, 2, [20.0, 28.4, 31.2]) == 28.4
    assert proj_for(20.0, 11.0, 5, [20.0, 28.4, 31.2]) == 31.2   # more games than frozen: the last
    assert proj_for(20.0, 11.0, 0, [20.0, 28.4, 31.2]) == 0.0
