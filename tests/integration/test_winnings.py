"""Winnings (winnings.py): pool = buy-in × paid members + extras; only paid members collect; `would` = everyone paid."""
from backend.fantasy_2026_27 import winnings
from tests.integration.conftest import S


def test_pool_and_payouts(league):
    cur = league.cur
    cur.execute("SELECT id, owner_user_id FROM fantasy_teams WHERE scenario = %s ORDER BY id", (S,))
    teams = cur.fetchall()
    winnings.save(cur, S, {"paid": [teams[0]["owner_user_id"]], "extras": [{"name": "Cody", "amount": 25}], "weekly": 5})
    w = winnings.winnings(cur, S)
    assert w["actual"]["pool"] == 25 * 1 + 25
    assert w["would"]["pool"] == 25 * len(teams) + 25
    assert w["actual"]["regular"] <= w["actual"]["pool"]
    for r in w["actual"]["rows"]:
        if r["winner"]:
            assert r["winner"]["team"] == teams[0]["id"], "only a paid team collects"
    playoff_rows = [r for r in w["actual"]["rows"] if r["kind"] == "playoff"]
    assert round(sum(r["amount"] for r in playoff_rows), 2) == round(w["actual"]["playoff"], 2)


def test_a_tied_top_score_splits_the_week(league, monkeypatch):
    """Commissioner 2026-12-17: weekly prizes have no tiebreaker — teams tied for the top score split it evenly."""
    cur = league.cur
    cur.execute("SELECT id, owner_user_id FROM fantasy_teams WHERE scenario = %s ORDER BY id", (S,))
    teams = cur.fetchall()
    winnings.save(cur, S, {"paid": [t["owner_user_id"] for t in teams], "weekly": 5})
    side = lambda t, pts: {"team": {"id": t["id"]}, "score": pts}  # noqa: E731
    week = {"week": 1, "status": "final", "matchups": [{"home": side(teams[0], 200.5), "away": side(teams[1], 200.5), "final": True},
                                                       {"home": side(teams[2], 150.0), "away": side(teams[2], 150.0), "final": True}]}
    monkeypatch.setattr(winnings, "kept_results", lambda cur, scenario: {"weeks": [week], "playoffs": None})
    w = winnings.winnings(cur, S)["actual"]
    row = next(r for r in w["rows"] if r["kind"] == "week" and r["week"] == 1)
    assert [x["team"] for x in row["winners"]] == [teams[0]["id"], teams[1]["id"]]
    assert [x["amount"] for x in row["winners"]] == [row["amount"] / 2] * 2
    assert w["totals"] == {teams[0]["id"]: row["amount"] / 2, teams[1]["id"]: row["amount"] / 2}
