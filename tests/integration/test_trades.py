"""Trades (2026-10-17): propose → accept → commissioner approves; both rosters must end up legal; nothing moves before
approval; an approval that's no longer legal is refused. Slots here: G, F, C, Bench (4). Every test starts from
fill_positions: A = pa1 G, xf F, pb1 C; B = pb2 G, pa2 F, xc C."""
import pytest

from backend.fantasy_2026_27 import trades
from tests.integration.conftest import A, B, C, S, fill_positions

ADMIN = {"is_admin": True, "discord_id": "admin"}


def owner(cur, team):
    cur.execute("SELECT owner_user_id FROM fantasy_teams WHERE id = %s", (team,))
    return {"discord_id": cur.fetchone()["owner_user_id"]}


def team_of(cur, pid):
    cur.execute("SELECT team_id, slot FROM fantasy_rosters WHERE scenario = %s AND player_id = %s", (S, pid))
    r = cur.fetchone()
    return (r["team_id"], r["slot"]) if r else None


def done_draft(cur):
    cur.execute("UPDATE fantasy_drafts SET status = 'complete' WHERE scenario = %s", (S,))
    fill_positions(cur)


def bench(cur, team, pid):
    cur.execute("INSERT INTO fantasy_rosters (scenario, team_id, slot, player_id) VALUES (%s, %s, 'BENCH', %s)", (S, team, pid))


def test_propose_accept_approve(league):
    cur = league.cur
    done_draft(cur)
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1"], ["pb2"], [])        # G for G
    trades.respond(cur, S, owner(cur, B), tid, "accept")
    assert team_of(cur, "pa1")[0] == A                                               # nothing moves until approved
    with pytest.raises(PermissionError):
        trades.decide(cur, S, owner(cur, A), tid, True)
    trades.decide(cur, S, ADMIN, tid, True)
    assert team_of(cur, "pa1")[0] == B and team_of(cur, "pb2")[0] == A
    cur.execute("SELECT count(*) AS n FROM fantasy_transactions WHERE scenario = %s AND via = 'trade'", (S,))
    assert cur.fetchone()["n"] == 4                                                   # an add and a drop per player


def test_illegal_roster_refused(league):
    cur = league.cur
    done_draft(cur)
    bench(cur, A, "xg")
    bench(cur, B, "pc1")
    r = trades.check(cur, S, A, B, [], ["pc1"], ())                                    # A: 4 + 1 = 5 players, 4 spots
    assert not r["from"]["ok"] and r["from"]["problem"] == "over" and r["from"]["count"] == 5 and r["from"]["max"] == 4
    with pytest.raises(ValueError, match="your roster"):
        trades.propose(cur, S, owner(cur, A), A, B, [], ["pc1"], [])
    trades.propose(cur, S, owner(cur, A), A, B, [], ["pc1"], ["xg"])                     # dropping a guard makes it legal


def test_every_team_keeps_a_g_f_c(league):
    """Commissioner 2026-12-17: at least one G / F / C / TM on each side after the trade (this league has no TM spot)."""
    cur = league.cur
    done_draft(cur)
    r = trades.check(cur, S, A, B, ["pb1"], ["pb2"], ())                               # A sends its only C
    assert r["from"]["problem"] == "short" and r["from"]["has"] == {"G": True, "F": True, "C": False}
    with pytest.raises(ValueError, match="your roster after the trade: no C"):
        trades.propose(cur, S, owner(cur, A), A, B, ["pb1"], ["pb2"], [])
    with pytest.raises(ValueError, match="their roster after the trade: no C"):     # dead on arrival: drops can't fix it
        trades.propose(cur, S, owner(cur, A), A, B, [], ["xc"], [])                    # B's only C
    bench(cur, B, "pc1")
    bench(cur, A, "xg")
    r = trades.check(cur, S, A, B, [], ["pc1"], ())
    assert r["to"]["ok"] and r["from"]["problem"] == "over"                            # too many: their own drops fix it


def test_only_the_right_people_act(league):
    cur = league.cur
    done_draft(cur)
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1"], ["pb2"], [])
    with pytest.raises(PermissionError):
        trades.respond(cur, S, owner(cur, A), tid, "accept")                          # can't accept your own offer
    trades.respond(cur, S, owner(cur, A), tid, "cancel")
    with pytest.raises(ValueError):
        trades.respond(cur, S, owner(cur, B), tid, "accept")                          # cancelled


def test_approval_rechecks_rosters(league):
    cur = league.cur
    done_draft(cur)
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1"], ["pb2"], [])
    trades.respond(cur, S, owner(cur, B), tid, "accept")
    cur.execute("DELETE FROM fantasy_rosters WHERE scenario = %s AND player_id = 'pb2'", (S,))  # B dropped him meanwhile
    with pytest.raises(ValueError, match="can't go through"):
        trades.decide(cur, S, ADMIN, tid, True)


def test_counter(league):
    cur = league.cur
    done_draft(cur)
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1"], ["pb2"], [])
    trades.respond(cur, S, owner(cur, B), tid, "counter")
    cur.execute("SELECT status FROM fantasy_trades WHERE id = %s", (tid,))
    assert cur.fetchone()["status"] == "countered"
    trades.propose(cur, S, owner(cur, B), B, A, ["pb2"], ["pa1"], [])                  # the counter itself


def test_player_on_ir_not_tradeable(league):
    """Commissioner 2026-12-17: nobody on IR can be traded, his IR weeks up or not (was: tradeable once they were)."""
    cur = league.cur
    done_draft(cur)
    cur.execute("UPDATE fantasy_rosters SET slot = 'IR', ir_until = 4 WHERE scenario = %s AND player_id = 'pb1'", (S,))
    with pytest.raises(ValueError, match="your roster after the trade: Beta One is on IR"):
        trades.propose(cur, S, owner(cur, A), A, B, ["pb1"], ["pa2"], [])               # locked through week 4
    cur.execute("UPDATE fantasy_rosters SET ir_until = 1 WHERE scenario = %s AND player_id = 'pb1'", (S,))
    with pytest.raises(ValueError, match="Beta One is on IR"):
        trades.propose(cur, S, owner(cur, A), A, B, ["pb1"], ["pa2"], [])               # IR weeks up, still on IR
    bench(cur, B, "pc1")
    with pytest.raises(ValueError, match="their roster after the trade: Beta One is on IR"):
        trades.propose(cur, S, owner(cur, B), B, A, ["pc1"], ["pb1"], [])               # asking for him: same
    r = trades.check(cur, S, B, A, ["pc1"], ["pb1"], ())
    assert r["to"]["problem"] == "who"


def test_their_drops_are_theirs_to_pick(league):
    """Commissioner 2026-12-17: a 2-for-1 can be sent without the proposer picking the other team's drops; the other
    team can't accept until its own roster after the trade is legal (its drops)."""
    cur = league.cur
    done_draft(cur)
    bench(cur, A, "xg")
    bench(cur, B, "pc1")                                                                 # both at 4 of 4
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1", "xg"], ["pb2"], [])       # B ends up with 5
    with pytest.raises(ValueError, match="your roster after the trade"):
        trades.respond(cur, S, owner(cur, B), tid, "accept")                          # no drops: refused
    cur.execute("SELECT status FROM fantasy_trades WHERE id = %s", (tid,))
    assert cur.fetchone()["status"] == "proposed"
    trades.respond(cur, S, owner(cur, B), tid, "accept", ["pc1"])                     # B picks its own drop
    trades.decide(cur, S, ADMIN, tid, True)
    assert team_of(cur, "pc1") is None and team_of(cur, "pa1")[0] == B and team_of(cur, "pb2")[0] == A


def test_drops_only_on_approval(league):
    cur = league.cur
    done_draft(cur)
    bench(cur, A, "xg")
    bench(cur, B, "pc1")
    tid = trades.propose(cur, S, owner(cur, A), A, B, [], ["pc1"], ["xg"])
    trades.respond(cur, S, owner(cur, B), tid, "accept")
    assert team_of(cur, "xg")[0] == A                                                   # the drop waits for approval
    trades.decide(cur, S, ADMIN, tid, False)
    assert team_of(cur, "xg")[0] == A                                                   # rejected: never dropped


def test_traded_player_locked_on_his_old_team_goes_to_waivers_when_dropped(league):
    """2026-10-27 (Zion for Dylan Harper, then Harper dropped): he's locked on his old team's roster this week, so the
    new team's drop is real — waivers, not straight to free agents — though he never locked for the team dropping him."""
    from datetime import date
    from backend.fantasy_2026_27 import transactions, waivers
    cur = league.cur
    done_draft(cur)
    league.commit()
    league.clock(date(2025, 10, 21))                                   # BBB plays: pb2 locks into B's week 1
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1"], ["pb2"], [])
    trades.respond(cur, S, owner(cur, B), tid, "accept")
    trades.decide(cur, S, ADMIN, tid, True)
    cur.execute("SELECT team_id FROM fantasy_lock_ledger WHERE scenario = %s AND entity_id = 'pb2' AND week = 1", (S,))
    assert [r["team_id"] for r in cur.fetchall()] == [B]
    transactions.checkout(cur, S, ADMIN, A, [], ["pb2"], apply=True)
    assert "pb2" in waivers.on_waivers(cur, S)


def test_listing_shows_each_players_numbers_as_of_the_trade(league):
    """Commissioner 2026-12-14: a trade shows each player's season MAX / AVG / GP as of the trade's latest move — only
    games over by then — the numbers the Players page showed at that moment."""
    from datetime import date, datetime, timezone

    from backend.fantasy_2026_27 import board
    cur = league.cur
    done_draft(cur)
    tid = trades.propose(cur, S, owner(cur, A), A, B, ["pa1"], ["pb2"], [])
    stats = lambda: {e["id"]: e["stats"] for t in trades.listing(cur, S)["trades"] if t["id"] == tid for e in t["give"] + t["get"]}  # noqa: E731
    cur.execute("UPDATE fantasy_trades SET updated_at = %s WHERE id = %s", (datetime(2025, 10, 22, 18, tzinfo=timezone.utc), tid))
    then = stats()
    assert then["pa1"]["gp"] == 1 and then["pb2"]["gp"] == 1                         # g1 (Oct 21) only; g2 is Oct 23
    cur.execute("UPDATE fantasy_trades SET updated_at = %s WHERE id = %s", (datetime(2025, 10, 24, 18, tzinfo=timezone.utc), tid))
    later = stats()
    assert later["pa1"]["gp"] == 2 and later["pa1"]["avg"] != then["pa1"]["avg"]
    league.clock(date(2025, 10, 24))
    now = board.actual(cur, S, "season")["players"]["pa1"]
    assert {k: now[k] for k in ("max", "avg", "gp")} == later["pa1"]                  # the Players page's numbers then
