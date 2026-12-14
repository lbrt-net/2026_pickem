"""Weekly projections: 25% preseason + 75% his average over the last 4 weeks once he has 4+ games there, else preseason
(DECISIONS.md "Weekly projections", 2026-10-20). A player out injured keeps his preseason number."""
from datetime import date

from psycopg2.extras import Json

from backend.fantasy_2026_27 import lineup, projections
from tests.integration.conftest import A, C, S


def _entry(cur, team, eid, week=None):
    return next(e for e in lineup.week_view(cur, S, team, week)["entries"] if e["id"] == eid)


def test_rule():
    assert projections.season_weight(0) == projections.season_weight(3) == 0.0       # under 4 recent games: preseason
    assert projections.season_weight(4) == projections.season_weight(12) == 0.75    # 4+: 75% the last 4 weeks


def test_week_one_games_already_count(league):
    cur = league.cur
    cur.execute("INSERT INTO fantasy_pool (season, player_id, name, proj_avg, proj_week, source) VALUES ('2025-26', 'pa1', 'Alpha One', 40, %s, 'manual')",
                (Json({"e": [40, 45, 50]}),))
    league.clock(date(2025, 10, 22))                 # week 1: he's played one game (37.5), one left
    e = _entry(cur, A, "pa1", 1)
    assert e["game_proj"] == 40                          # one game in the last 4 weeks (< 4): still preseason
    # the week total is built from the same per-game numbers: each remaining game's own number, never below his 37.5
    left = [g for g in e["games"] if not g["played"]]
    assert left and all(g["proj"] is not None for g in left)
    # chance of playing: lineup._chances — no preseason availability in the test league → recent share, 0.9 this early
    want = projections.week_best(40, 5 / 0.5642 / 40, [g["proj"] / e["game_proj"] for g in left], {"zero": 0.0, "q": 0.9}, 37.5)
    assert e["projected"] > 37.5 and abs(e["projected"] - want) < 0.3


def test_different_games_beat_their_average():
    # 27.1 and 28.1 have a higher expected best than two games of 27.6
    lvl = 27.6
    assert projections.week_best(lvl, 0.3, [27.1 / lvl, 28.1 / lvl], None, None) > projections.week_best(lvl, 0.3, [1.0, 1.0], None, None)


def test_no_games_no_change_however_late(league):
    cur = league.cur
    cur.execute("INSERT INTO fantasy_players (id, name, position, nba_team) VALUES ('pz1', 'Zed Hurt', 'G', 'AAA')")
    cur.execute("INSERT INTO fantasy_rosters (scenario, team_id, slot, player_id, pick_no) VALUES (%s, %s, 'BENCH', 'pz1', 9)", (S, C))
    cur.execute("INSERT INTO fantasy_pool (season, player_id, name, proj_avg, source) VALUES ('2025-26', 'pz1', 'Zed Hurt', 22, 'manual')")
    league.clock(date(2025, 11, 5))                  # week 3, still no games: still exactly his preseason number
    assert _entry(cur, C, "pz1")["game_proj"] == 22


def test_game_factors():
    from datetime import date as d
    from backend.fantasy_2026_27 import opponent
    day = d(2025, 11, 5)
    blank = {"rating": {}, "lg": None, "dates": {"BBB": {d(2025, 11, 4)}}}
    assert opponent.factor(blank, "AAA", True, day) > opponent.factor(blank, "AAA", False, day)   # home from day 1
    assert opponent.factor(blank, "BBB", True, day) > opponent.factor(blank, "AAA", True, day)    # opponent played yesterday
    lg = (114.0, 99.0, 0.0)
    soft = {"rating": {"SFT": (120.0, 103.0, -5.0), "AVG": lg}, "lg": lg, "dates": {}}
    assert opponent.factor(soft, "SFT", True, day) > opponent.factor(soft, "AVG", True, day)      # soft, fast, weak opponent
    # opponent ratings start at the league average: 1 game played = 1/14 of the way to its own number
    assert opponent._ramp(114.0, [128.0]) == 115.0


def test_week_is_chance_of_k_games_times_best_of_k():
    # 3 identical games, 87% each, no whole-week-out chance: Σ P(k games) × expected best of k
    from math import comb
    lvl, cv, q = 30.4, 0.3725, 0.865
    best = [0.0] + [projections.week_best(lvl, cv, [1.0] * k, None, None) for k in (1, 2, 3)]
    want = sum(comb(3, k) * q ** k * (1 - q) ** (3 - k) * best[k] for k in range(4))
    assert abs(projections.week_best(lvl, cv, [1.0] * 3, {"zero": 0.0, "q": q}, None) - want) < 0.05


def test_healthy_player_never_loses_a_whole_week_at_random(league):
    """_chances alone (each game's chance); the whole-week chance comes after, from week_play_chance (2026-11-30)."""
    from backend.fantasy_2026_27 import lineup as lu
    cur = league.cur
    e = {"id": "pa1", "kind": "player", "nba_team": "AAA"}
    zero, qs = lu._chances(cur, e, "2025-26", date(2025, 10, 20), 3, {"zero": 0.17, "q": 0.96})
    assert zero == 0.0 and qs == [0.96] * 3          # the season model's 17% stretch share isn't charged to his week


def test_on_the_injury_report_is_never_a_sure_thing(league):
    """2026-10-26 (week 1: Knueppel 100%, never played): on the report, his next game is in doubt even with no games
    yet. 2026-11-03: but only by the games he really missed / is out before his return — no made-up floor — and a short
    absence leaves every later game at his usual chance (one day off had read 41% to play neither of two games)."""
    from backend.fantasy_2026_27 import lineup as lu
    cur = league.cur
    e = {"id": "pa1", "kind": "player", "nba_team": "AAA"}
    av = {"zero": 0.0, "q": 0.96}
    sc = 0.96 / lu.MISS_STREAK[0]
    _, qs = lu._chances(cur, e, "2025-26", date(2025, 10, 20), 3, av, {"status": "Out"}, out_now=1)
    assert abs(qs[0] - lu.MISS_STREAK[2] * sc) < 1e-9 and qs[1:] == [0.96, 0.96]   # out 1 this week: next game in doubt only
    _, qs = lu._chances(cur, e, "2025-26", date(2025, 10, 20), 3, av, {"status": "Day-To-Day"})
    assert qs[0] < 0.55 and qs[1:] == [0.96, 0.96]
    p = lu._play_prob(cur, e, "2025-26", date(2025, 10, 20), True, 2, False, av, {"status": "Day-To-Day"})
    assert 0.9 < p < 0.99                                    # not a sure thing, not a coin flip either
    # healthy: 2026-11-30, never a sure thing either — his week's 1+ chance is the fitted week_play_chance (~97.5%)
    assert abs(lu._play_prob(cur, e, "2025-26", date(2025, 10, 20), True, 3, False, av) - lu.week_play_chance(0.96, 0, 3)) < 0.01   # (less a game cut short)


def test_one_missed_game_costs_about_one_game_of_max():
    """2026-11-03 (Siakam 15 on two games, a 29 week): a one-game absence with two games left lands near his healthy
    best of two, not half of it; a long absence still sinks it."""
    from backend.fantasy_2026_27 import lineup as lu
    q = 0.95
    healthy = projections.week_dist(25, 0.3, [1, 1], None, None, [q, q])[0]
    assert lu._streak_week(25, 0.3, [1, 1], None, q, 1, True)[0] > 0.9 * healthy
    assert lu._streak_week(25, 0.3, [1, 1], None, q, 6, False)[0] < 0.4 * healthy


def test_return_week_counts_only_games_after_the_return_date():
    from datetime import date as d
    weeks = [{"week": 1, "start": d(2026, 10, 19), "end": d(2026, 10, 25)}, {"week": 2, "start": d(2026, 10, 26), "end": d(2026, 11, 1)},
             {"week": 3, "start": d(2026, 11, 2), "end": d(2026, 11, 8)}]
    dates = {1: [d(2026, 10, 21), d(2026, 10, 23), d(2026, 10, 25)], 2: [d(2026, 10, 27), d(2026, 10, 29), d(2026, 10, 31)],
             3: [d(2026, 11, 3), d(2026, 11, 5), d(2026, 11, 8)]}
    curve = {"e": [30, 36, 40], "p25": [22, 30, 34], "p90": [45, 49, 51]}
    wp = projections.week_projection(curve, {1: 3, 2: 3, 3: 3}, weeks, None, d(2026, 11, 8), dates)
    assert [w["plays"] for w in wp] == [0, 0, 1]          # out weeks 1–2; back Nov 8 = only that game in week 3
    assert [w["can"] for w in wp] == [0, 0, 1]            # the games shown: what he can play, not his team's 3
    # hurt now (today = Oct 28, in week 2): the injury takes out only games from today on (2026-12-13) — week 1 is
    # untouched, week 2 keeps its Oct 27 game, week 3 is still only the return-day game
    wp = projections.week_projection(curve, {1: 3, 2: 3, 3: 3}, weeks, None, d(2026, 11, 8), dates, d(2026, 10, 28))
    assert [w["can"] for w in wp] == [3, 1, 1] and wp[0]["plays"] == 3 and wp[0]["e"] > 0


def test_pickups_only_for_winless_teams(league):
    from backend.fantasy_2026_27 import pickups
    assert pickups.pickups(league.cur, S, A) == {"show": False}   # week 1, nobody has lost three yet


def test_pickups_runs_for_a_winless_team(league, monkeypatch):
    from backend.fantasy_2026_27 import pickups
    monkeypatch.setattr(pickups, "winless", lambda *a: True)
    monkeypatch.setattr(pickups, "ON", True)
    out = pickups.pickups(league.cur, S, A, 1)
    assert out["show"] and set(out) >= {"week", "starts", "adds"}
    assert all(a["drop"] and a["why"] for a in out["adds"])   # an add is only shown with a safe drop


def test_pickups_with_injuries_and_text_dates(league, monkeypatch):
    """Live week views carry the week's start as text (2026-11-08 crash); injuries feed the facts."""
    from backend.fantasy_2026_27 import lineup as lu, pickups
    cur = league.cur
    cur.execute("INSERT INTO nba_injuries (player_id, name, team, status, return_date) VALUES "
                "('pc1', 'Cee One', 'CCC', 'Out', '2025-11-20'), ('pb1', 'Beta One', 'BBB', 'Day-To-Day', NULL) ON CONFLICT DO NOTHING")
    real = lu.week_view

    def text_dates(*a, **k):
        v = real(*a, **k)
        v["week"] = {**v["week"], "start": str(v["week"]["start"]), "end": str(v["week"]["end"])}
        return v
    monkeypatch.setattr(pickups, "week_view", text_dates)
    out = pickups.pickups(cur, S, A, None, force=True)
    assert out["show"] and "depth" in out


def test_v2_from_week_7_finished_weeks_and_clutch_split_out(league):
    """2026-11-30 (commissioner): from Week 7 on, one game's number = 70% prior (preseason, clutch-free, worth 10 games,
    + his clutch-free games this season) + 30% his last 4 finished weeks, + expected clutch; Weeks 1–6 keep 25/75."""
    from backend.fantasy_2026_27 import logic, scoring as scoring_mod
    cur = league.cur
    cur.execute("INSERT INTO fantasy_pool (season, player_id, name, proj_avg, proj_week, source) VALUES ('2025-26', 'pa1', 'Alpha One', 40, %s, 'manual')",
                (Json({"e": [40, 45, 50], "clutch_pg": 0.5}),))
    league.commit()
    rules = scoring_mod.league_rules(cur, S)
    league.clock(date(2025, 11, 25))                                   # Week 6: the old rule (2 games in 4 weeks < 4 → preseason)
    assert _entry(cur, A, "pa1")["game_proj"] == 40
    league.clock(date(2025, 12, 2))                                    # Week 7
    rows = [dict(pts=30, dreb=5, ast=5, fgm=15, fga=15), dict(pts=10, dreb=2, ast=2, fgm=5, fga=5)]   # his Week 1 games (conftest)
    season = [logic.player_points(r, rules) for r in rows]
    pre_nc = 40 - projections.clutch_fp(rules, 0.5)
    prior = (10 * pre_nc + sum(season)) / 12                           # no games in Weeks 3–6: the prior alone
    want = prior + projections.clutch_fp(rules, 0.5)                   # under 3 games: his 3-season clutch
    assert abs(_entry(cur, A, "pa1")["game_proj"] - want) < 0.06


def test_v2_rule():
    from backend.fantasy_2026_27 import scoring as scoring_mod
    rules = {"player": scoring_mod.DEFAULT["player"]}
    inp = {"season": [20.0] * 20, "recent": [30.0] * 10, "n": 20, "pts": 400.0, "clutch": 10.0}
    c = projections.expected_clutch(inp, 0.4)
    assert abs(c - (-0.0667 + 0.0278 * 20 + 0.1144 * 0.5 + 0.2558 * 0.4)) < 1e-9
    pre_nc = 25 - projections.clutch_fp(rules, 0.4)
    prior = (10 * pre_nc + 400) / 30
    assert abs(projections.blend_v2(25, inp, rules, 0.4) - (0.7 * prior + 0.3 * 30 + projections.clutch_fp(rules, c))) < 1e-9
    assert projections.blend_v2(25, None, rules, None) == 25                       # an NBA team, no games: preseason


def test_week_play_chance_from_box_scores():
    """2026-11-30: 1+ game this week, fitted on '24–'26 (said 30–70% had played 11–39%, said 98%+ missed 1 week in 11):
    a regular is ~97–98%, not 100%; a deep-bench player who played his last game still usually plays; every missed game
    in a row lowers it; more games raise it."""
    from backend.fantasy_2026_27 import lineup as lu
    assert 0.96 < lu.week_play_chance(0.96, 0, 3) < 0.99
    assert lu.week_play_chance(0.2, 0, 3) > 0.8
    chances = [lu.week_play_chance(0.9, s, 3) for s in range(0, 7)]
    assert chances == sorted(chances, reverse=True) and chances[6] < 0.35
    assert lu.week_play_chance(0.9, 1, 4) > lu.week_play_chance(0.9, 1, 2)
