"""The Recap page (DECISIONS.md 2026-10-10): Draft Grades now, Draft Value live from Week 1's start, then each week.

Draft Grades are in fantasy points — the only metric. Points added = a player's projected weekly MAX (PROJ MAX) − the
best player still free at his position after the draft (G / F / C / TM). A team's grade = the plain sum of its starters'.
The yardstick for each pick's color is what that resource usually buys:
- auction: the money actually spent buys points on a curve (worth = min bid + k · points^1.25, k fit on the whole
  draft's spending); "worth" is that price, "usually gets" its inverse. Unspent money is its own ding.
- snake: what pick N normally gets — the Nth-best player by points added.
Frozen when the draft completes (rosters change after; the grades don't), so the page just reads them.
"""
import itertools
import json
import threading
import time
from datetime import date, datetime, timedelta, timezone

from . import engine, etch as etch_mod
from . import scoring as scoring_mod
from .snapshots import proj_for
from . import projections
from . import history
from .weeks import league_settings

CURVE = 1.25
POS = ("G", "F", "C", "TEAM")


def init_schema(cur) -> None:
    cur.execute("""
        CREATE TABLE IF NOT EXISTS fantasy_recaps (
            scenario TEXT NOT NULL,
            kind     TEXT NOT NULL,            -- draft / week / value (Draft Value, saved nightly)
            week     INTEGER NOT NULL DEFAULT 0,
            data     JSONB NOT NULL,
            built_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (scenario, kind, week)
        )
    """)


def _entities(cur, scenario: str, season: str) -> tuple[list, dict]:
    """(drafted picks, every pool entity id → {name, pos, nba_team, proj, kind})."""
    # the PROJ MAX the draft list showed (projections.shown_max), not the raw season column — the raw one counts weeks
    # he's out as zeros, so e.g. Markkanen read 25.7 here against 32.8 on the list and came out "worth $1" (2026-10-17)
    cur.execute("SELECT player_id AS id, name, position AS pos, nba_team, proj_max, proj_weeks FROM fantasy_pool WHERE season = %s", (season,))
    pool = {r["id"]: {"id": r["id"], "kind": "player", "name": r["name"], "pos": r["pos"], "nba_team": r["nba_team"],
                      "proj": projections.shown_max(r["proj_weeks"], r["proj_max"])} for r in cur.fetchall() if r["proj_max"] is not None}
    cur.execute("SELECT t.team AS id, n.name, t.proj_max FROM fantasy_team_pool t LEFT JOIN fantasy_nba_teams n ON n.id = t.team WHERE t.season = %s", (season,))
    for r in cur.fetchall():
        if r["proj_max"] is not None:
            pool[r["id"]] = {"id": r["id"], "kind": "nba_team", "name": r["name"] or r["id"], "pos": "TEAM",
                             "nba_team": r["id"], "proj": r["proj_max"]}
    # the draft as it was made (fantasy_draft_picks) — not today's rosters, which lose drafted players to drops / trades
    from .draft import _picks
    return [{"team_id": r["team_id"], "slot": r["slot"], "id": r["player_id"] or r["nba_team_id"], "pick_no": r["pick_no"], "price": r["price"]}
            for r in _picks(cur, scenario)], pool


def build_draft(cur, scenario: str) -> dict | None:
    s = league_settings(cur, scenario)
    cur.execute("SELECT season FROM fantasy_leagues WHERE scenario = %s", (scenario,))
    season = cur.fetchone()["season"]
    picks, pool = _entities(cur, scenario, season)
    picks = [p for p in picks if p["id"] in pool]
    if not picks:
        return None
    drafted = {p["id"] for p in picks}
    repl = {}
    for pos in POS:
        free = sorted((e for e in pool.values() if e["pos"] == pos and e["id"] not in drafted), key=lambda e: -e["proj"])
        if free:
            repl[pos] = {"id": free[0]["id"], "name": free[0]["name"], "kind": free[0]["kind"], "nba_team": free[0]["nba_team"],
                         "proj": round(free[0]["proj"], 1)}
    auction = s.get("draft_type") == "auction" and all(p["price"] is not None for p in picks)
    m = s.get("auction_min_bid", 1)
    rows = []
    for p in picks:
        e = pool[p["id"]]
        pa = round(e["proj"] - repl.get(e["pos"], {"proj": 0})["proj"], 1)
        rows.append({**{k: e[k] for k in ("id", "kind", "name", "pos", "nba_team")}, "team_id": p["team_id"], "slot": p["slot"],
                     "pick_no": p["pick_no"], "price": p["price"], "proj": round(e["proj"], 1), "added": pa})
    if auction:
        pos_pts = sum(max(r["added"], 0) ** CURVE for r in rows)
        k = sum(max(r["price"] - m, 0) for r in rows) / pos_pts if pos_pts else 0
        for r in rows:
            r["worth"] = round(m + k * max(r["added"], 0) ** CURVE)
            usual = ((r["price"] - m) / k) ** (1 / CURVE) if k and r["price"] > m else 0.0
            r["usual"] = round(usual, 1)                       # what this price usually gets, in points added
            r["vs"] = round(r["added"] - usual, 1)             # the color
    else:
        ranked = sorted((max(e["proj"] - repl.get(e["pos"], {"proj": 0})["proj"], -99) for e in pool.values()), reverse=True)
        for r in rows:
            usual = ranked[r["pick_no"] - 1] if r["pick_no"] - 1 < len(ranked) else 0.0
            r["usual"] = round(usual, 1)
            r["vs"] = round(r["added"] - usual, 1)
    cur.execute("SELECT id, name, abbreviation, color, glyph, owner_user_id, logo_updated, picture_url, picture_mode FROM fantasy_teams WHERE scenario = %s", (scenario,))
    from .settings import logo_url
    teams = {}
    for t in cur.fetchall():
        t = dict(t)
        t["logo_url"] = logo_url(t)
        for k in ("logo_updated", "picture_url", "picture_mode"):
            t.pop(k)
        teams[t["id"]] = t
    budget = s.get("auction_budget", 200)
    for tid, t in teams.items():
        mine = [r for r in rows if r["team_id"] == tid]
        t["added"] = round(sum(r["added"] for r in mine if r["slot"] not in ("BENCH", "IR")), 1)
        t["unspent"] = (budget - sum(r["price"] or 0 for r in mine)) if auction else None
        t["top"] = max(mine, key=lambda r: r["proj"])["id"] if mine else None
    order = sorted(teams, key=lambda t: -teams[t]["added"])
    return {"type": "auction" if auction else "snake", "draft_type": s.get("draft_type"), "budget": budget if auction else None,
            "replacement": repl, "teams": [teams[t] for t in order], "picks": rows, "awards": _awards(rows, teams, auction, budget),
            "built_at": datetime.now(timezone.utc).isoformat()}


def _awards(rows: list, teams: dict, auction: bool, budget: int) -> dict:
    top3 = lambda xs, key: sorted(xs, key=key)[:3]
    out = {"worst": top3(rows, lambda r: r["added"])}
    if auction:
        out["best_buy"] = top3(rows, lambda r: -(r["worth"] - r["price"]))
        cheap = [r for r in rows if r["price"] <= budget * 0.10]
        out["best_cheap"] = top3(cheap, lambda r: -r["added"])
        out["overpay"] = top3(rows, lambda r: -(r["price"] - r["worth"]))
    else:
        n = max(r["pick_no"] for r in rows)
        out["best_pick"] = top3(rows, lambda r: -r["vs"])
        out["best_late"] = top3([r for r in rows if r["pick_no"] > n * 2 / 3], lambda r: -r["vs"])
        out["reach"] = top3(rows, lambda r: r["vs"])
    bench = {}
    for r in rows:
        if r["slot"] == "BENCH":
            bench.setdefault(r["team_id"], []).append(r)
    out["bench"] = sorted(({"team_id": t, "added": round(sum(x["added"] for x in b), 1), "players": [x["id"] for x in b]}
                           for t, b in bench.items()), key=lambda x: -x["added"])[:3]
    return {k: ([x["id"] if "id" in x and "team_id" in x and "pick_no" in x else x for x in v]) for k, v in out.items()}


def freeze_draft(cur, scenario: str) -> dict | None:
    data = build_draft(cur, scenario)
    if data:
        cur.execute("""INSERT INTO fantasy_recaps (scenario, kind, week, data) VALUES (%s, 'draft', 0, %s)
                       ON CONFLICT (scenario, kind, week) DO UPDATE SET data = EXCLUDED.data, built_at = now()""",
                    (scenario, json.dumps(data)))
    return data


# ---------------- weekly recap (canvas "Weekly Report" + "optional awards") ----------------
SLOT_ORDER = {"G": 0, "F": 1, "C": 2, "FLEX": 3, "TEAM": 4}
STARTER = ("G", "F", "C", "FLEX", "TEAM")


def _games(cur, season: str, lo, hi, rules: dict) -> dict:
    """entity id → that window's games: {date, pts, bd (scoring parts), team, and for NBA teams the facts}."""
    out = {}
    cur.execute("""
        SELECT pg.player_id, pg.player_name, pg.team, pg.position, g.game_date, pg.pts, pg.fgm, pg.fga, pg.fg3m, pg.ftm, pg.fta,
               pg.oreb, pg.dreb, pg.ast, pg.stl, pg.blk, pg.tov, pg.blkd, pg.clutch_pts
        FROM nba_player_games pg JOIN nba_games g ON g.game_id = pg.game_id
        WHERE pg.season = %s AND g.game_type = 'regular' AND pg.minutes > 0 AND g.game_date BETWEEN %s AND %s
    """, (season, lo, hi))
    for r in cur.fetchall():
        sg = scoring_mod.score_game(rules["player"], scoring_mod.player_line(r))
        out.setdefault(r["player_id"], []).append({"date": r["game_date"].isoformat(), "pts": sg["total"], "bd": sg["breakdown"],
                                                   "team": r["team"], "name": r["player_name"], "pos": (r["position"] or "")[:1] or None})
    cur.execute("""
        SELECT game_id, game_date, home_team, away_team, home_score, away_score FROM nba_games
        WHERE season = %s AND game_type = 'regular' AND status = 'final' AND missing_since IS NULL AND game_date BETWEEN %s AND %s
    """, (season, lo, hi))
    games = cur.fetchall()
    ids = [g["game_id"] for g in games]
    tx = scoring_mod.team_extras(cur, ids)
    raw = {}
    if ids:
        cur.execute("SELECT game_id, team, opp_pts_fb, opp_pts_paint, opp_tov, dreb, opp_dreb, shot_clock_forced FROM nba_team_game_stats WHERE game_id = ANY(%s::text[])", (ids,))
        raw = {(r["game_id"], r["team"]): dict(r) for r in cur.fetchall()}
    for g in games:
        for t, o, mine, theirs in ((g["home_team"], g["away_team"], g["home_score"], g["away_score"]), (g["away_team"], g["home_team"], g["away_score"], g["home_score"])):
            sg = scoring_mod.score_game(rules["team"], scoring_mod.team_line(mine, theirs, tx.get((g["game_id"], t))))
            r = raw.get((g["game_id"], t), {})
            out.setdefault(t, []).append({"date": g["game_date"].isoformat(), "pts": sg["total"], "bd": sg["breakdown"], "team": t,
                                          "facts": {"opp": o, "opp_pts": theirs, "paint": r.get("opp_pts_paint"), "fb": r.get("opp_pts_fb"),
                                                    "tov": r.get("opp_tov"), "dreb": r.get("dreb"), "opp_dreb": r.get("opp_dreb"),
                                                    "scv": r.get("shot_clock_forced")}})
    return out


def _wk(rules: dict, kind: str, gs: list, upto: str | None = None) -> float:
    pts = [g["pts"] for g in gs if upto is None or g["date"] <= upto]
    return scoring_mod.week_score(rules["player" if kind == "player" else "team"], pts) or 0.0


def _best(gs: list):
    return max(gs, key=lambda g: g["pts"], default=None)


def _fits(slot: str, e: dict) -> bool:
    if slot == "TEAM":
        return e["kind"] == "nba_team"
    if e["kind"] == "nba_team":
        return False
    return slot == "FLEX" or (e.get("position") or "") == slot


def _best_lineup(es: list, slots: list) -> float:
    best = 0.0
    for combo in itertools.permutations(es, len(slots)):
        if all(_fits(sl, e) for sl, e in zip(slots, combo)):
            best = max(best, sum(e["score"] for e in combo))
    return round(best, 1)


IMP_AREA = 0.05  # Improbable win: the winner's Mon–Sat days under 50% must add to this much (0.5 − chance, summed)


def weekly(cur, scenario: str, week_no: int, preview: bool = False, explain: bool = False) -> dict | None:
    """One finished regular week's report: results, players of the week, free agents, versus projection, the
    optional awards (each only when it qualifies) and the standings with games behind over the last 5 weeks.
    preview=True (commissioner, never saved): a week still in progress, as if it ended now."""
    lg = engine.league(cur, scenario)
    season, today = lg["season"], engine.as_of(lg)
    weeks = engine.weeks_for_league(cur, lg)
    w = next((x for x in weeks if x["week"] == week_no and x["kind"] == "regular" and (x["end"] < today or (preview and x["start"] <= today))), None)
    if not w:
        return None
    rules = scoring_mod.league_rules(cur, scenario)
    res = engine.kept_results(cur, scenario)
    wk = next(x for x in res["weeks"] if x["week"] == week_no)
    lineups = etch_mod.week_lineups(cur, scenario, season, weeks, today)
    games = _games(cur, season, w["start"], w["end"], rules)
    sat = (w["end"] - timedelta(days=1)).isoformat()
    sun = w["end"].isoformat()
    teams, ents = {}, []
    for m in wk["matchups"]:
        for side in (m["home"], m["away"]):
            t = side["team"]
            teams[t["id"]] = {k: t.get(k) for k in ("id", "name", "abbreviation", "color", "glyph", "owner_user_id", "logo_url")}
            for e in lineups.get((t["id"], week_no), []):
                gs = games.get(e["id"], [])
                b = _best(gs)
                ents.append({"id": e["id"], "kind": e["kind"], "name": e["name"], "slot": e["slot"], "position": e.get("position"),
                             "nba_team": (b or {}).get("team") or e.get("nba_team"), "team_id": t["id"], "score": _wk(rules, e["kind"], gs),
                             "games": len(gs), "sat": _wk(rules, e["kind"], gs, sat), "only_sun": bool(gs) and all(g["date"] == sun for g in gs),
                             "bd": (b or {}).get("bd"), "facts": (b or {}).get("facts"),
                             "days": {g["date"]: round(g["pts"], 1) for g in gs}})  # each game's points by date (the week strip)
    score = {m[k]["team"]["id"]: m[k]["score"] for m in wk["matchups"] for k in ("home", "away")}
    starters = [e for e in ents if e["slot"] in STARTER]
    pairs = [(m["home"]["team"]["id"], m["away"]["team"]["id"]) for m in wk["matchups"]]

    def card(e):
        return {k: e.get(k) for k in ("id", "kind", "name", "position", "nba_team", "team_id", "score", "bd", "facts", "games", "days")}

    # results
    order = sorted(score, key=lambda t: -score[t])
    margins = sorted(({"winner": a if score[a] >= score[b] else b, "loser": b if score[a] >= score[b] else a,
                       "margin": round(abs(score[a] - score[b]), 1)} for a, b in pairs
                      if round(score[a], 1) != round(score[b], 1)), key=lambda x: -x["margin"])  # a tie is nobody's win (2026-11-21)
    faces = {t: [card(e) for e in sorted((e for e in starters if e["team_id"] == t), key=lambda e: SLOT_ORDER.get(e["slot"], 9))] for t in teams}
    # players of the week: best starter at G / F / C / TM (a flex starter competes at his own position)
    potw = []
    for pos in ("G", "F", "C", "TEAM"):
        pool = [e for e in starters if (e["kind"] == "nba_team") == (pos == "TEAM") and (pos == "TEAM" or e.get("position") == pos)]
        if pool:
            potw.append(card(max(pool, key=lambda e: e["score"])))
    # free agents: nobody's at week's end, best 4 by score, only those who beat at least one starter
    owned = {e["id"] for e in ents}
    for es in [v for (tid, wn), v in lineups.items() if wn == week_no]:
        owned |= {e["id"] for e in es}
    low = min((e["score"] for e in starters), default=0)

    def free_agents(no_clutch=False):
        # no_clutch (2026-11-08): each game re-scored without the clutch bonus (+2 per clutch point), so the list
        # shows who was best on his regular box score
        out = []
        for eid, gs in games.items():
            if eid in owned:
                continue
            kind = "nba_team" if gs[0].get("facts") else "player"
            if no_clutch:
                gs = [{**g, "pts": round(g["pts"] - g["bd"].get("clutch_pts", 0), 1),
                       "bd": {k: v for k, v in g["bd"].items() if k != "clutch_pts"}} for g in gs]
            sc = _wk(rules, kind, gs)
            if sc > low:
                b = _best(gs)
                out.append({"id": eid, "kind": kind, "name": gs[0].get("name") or eid, "position": "TEAM" if kind == "nba_team" else b.get("pos"),
                            "nba_team": b["team"], "team_id": None, "score": sc, "bd": b["bd"], "facts": b.get("facts"), "games": len(gs)})
        return sorted(out, key=lambda x: -x["score"])[:4]
    fa, fa_nc = free_agents(), free_agents(no_clutch=True)
    if fa or fa_nc:
        cur.execute("SELECT player_id, name, position FROM fantasy_pool WHERE season = %s AND player_id = ANY(%s::text[])", (season, [x["id"] for x in fa + fa_nc]))
        meta = {r["player_id"]: r for r in cur.fetchall()}
        for x in fa + fa_nc:
            if x["id"] in meta:
                x["name"], x["position"] = meta[x["id"]]["name"], meta[x["id"]]["position"] or x["position"]
    # versus projection (projections frozen at the week's start; scaled by games played)
    cur.execute("SELECT entity_id, game_mean, game_sd, week_e FROM fantasy_proj_week WHERE scenario = %s AND week = %s", (scenario, week_no))
    snap = {r["entity_id"]: r for r in cur.fetchall()}
    vp = []
    for e in starters:
        if e["games"] and e["id"] in snap:
            pr = proj_for(snap[e["id"]]["game_mean"], snap[e["id"]]["game_sd"], e["games"], snap[e["id"]]["week_e"])
            vp.append({**card(e), "proj": pr, "diff": round(e["score"] - pr, 1)})
    versus = {"short": sorted(vp, key=lambda x: x["diff"])[:4], "beat": sorted(vp, key=lambda x: -x["diff"])[:4]} if vp else None
    if versus:
        # each row (2026-10-25): the days his NBA team played (a day he sat = OUT) and where this week ranks among his own
        # weekly scores — the last two seasons plus this one, this week included
        shown = {x["id"]: x for side in versus.values() for x in side}
        first = min((x["start"] for x in weeks if x["kind"] == "regular"), default=w["start"])
        season_games = _games(cur, season, first, w["end"], rules)
        for x in shown.values():
            tg = games.get(x.get("nba_team") or "", [])
            x["team_days"] = sorted({g["date"] for g in tg if g.get("facts")})
            mine = []
            for s_ in sorted(history.for_player(cur, x["id"]), key=lambda s_: s_.get("season", ""))[-2:]:
                mine += [wk_["max"] for wk_ in s_.get("weeks", []) if wk_.get("max") is not None]
            for x_w in weeks:
                if x_w["kind"] == "regular" and x_w["week"] <= week_no:
                    gs = [g for g in season_games.get(x["id"], []) if x_w["start"].isoformat() <= g["date"] <= x_w["end"].isoformat()]
                    if gs:
                        mine.append(_wk(rules, x["kind"], gs))
            if len(mine) >= 5:
                x["pctile"] = round(100 * (sum(1 for v in mine if v < x["score"]) + 0.5 * sum(1 for v in mine if v == x["score"])) / len(mine))
    if versus:
        versus = {"short": [x for x in versus["short"] if x["diff"] < 0], "beat": [x for x in versus["beat"] if x["diff"] > 0]}
    # optional awards
    awards = {}
    slots = [sl for sl in STARTER for _ in range(engine.settings(lg, cur)["roster_slots"].get(sl, 0))]
    lost = []
    for t in teams:
        mine = [e for e in ents if e["team_id"] == t and e["slot"] not in ("IR",)]
        gap = round(_best_lineup(mine, slots) - score[t], 1)
        if gap > 0:
            # the one swap worth the most: a bench player in, a starter out, the others free to change spots
            # (2026-11-21: Reid 42.0 fit only C / Flex, both outscored him, but Reid at C, Embiid to Flex, Bane to F
            # sits a 24.5 forward; the direct-swap rule found nobody and the card read "—")
            st_all = [e for e in mine if e["slot"] in STARTER]
            base = _best_lineup(st_all, slots)
            swaps = [(g, b_, s_) for b_ in mine if b_["slot"] == "BENCH" for s_ in st_all
                     if (g := round(_best_lineup([e for e in st_all if e is not s_] + [b_], slots) - base, 1)) > 0]
            bench = sorted((e for e in mine if e["slot"] == "BENCH"), key=lambda e: -e["score"])
            _, sat_e, st_e = max(swaps, key=lambda x: x[0]) if swaps else (0, bench[0] if bench else None, None)
            # the card shows one swap, so its number is that swap's difference (2026-11-08: Daniels 33.0 over LeBron
            # 21.0 read −13.0, the whole best-lineup gap, which another swap added to)
            lost.append({"team_id": t, "points": round(sat_e["score"] - st_e["score"], 1) if st_e else gap,  # = the swap's gain
                         "sat": card(sat_e) if sat_e else None, "started": card(st_e) if st_e else None})
    if lost:
        awards["bench"] = max(lost, key=lambda x: x["points"])
        awards["bench_top"] = sorted(lost, key=lambda x: -x["points"])[:3]  # the card's runners-up (2026-10-25)
    cur.execute("SELECT asof, team_a, team_b, p FROM fantasy_winprob_daily WHERE scenario = %s AND week = %s ORDER BY asof", (scenario, week_no))
    curves = {}
    for r in cur.fetchall():
        if w["start"] <= r["asof"] <= w["end"]:  # only the week's own days (before 2026-11-01 some were filed early)
            curves.setdefault((r["team_a"], r["team_b"]), []).append({"date": r["asof"].isoformat(), "p": r["p"]})
    # a week still under way (commissioner preview): the line ends at the chance right now, not a made-up 100% "Final"
    # (2026-11-07: Deco read 100% on Saturday afternoon)
    live_p = {}
    if w["end"] >= today:
        from . import winprob
        for m in winprob.served(cur, scenario, week_no)["matchups"]:
            live_p[(m["a"], m["b"])], live_p[(m["b"], m["a"])] = m["p"], 1 - m["p"]
    imp = []
    for (a, b), pts in curves.items():
        if a not in score or b not in score:
            continue
        a_won = score[a] > score[b]
        if w["end"] >= today:
            end = live_p.get((a, b))  # team a's chance now
            if end is None:
                continue
            end = end if a_won else 1 - end
        else:
            end = 1.0  # final: the winner won
        cur_ = [x["p"] if a_won else 1 - x["p"] for x in pts] + [end]
        days = [x["date"] for x in pts]
        # 2026-11-01: a long climb, not a last-day comeback (that's the Buzzer Beater) — read Mon–Sat only (the chance
        # before Sunday's games left out). The winner was under 50% some day, by IMP_AREA+ in all (0.5 − chance, summed);
        # ranked by 0.5 − chance summed over those days: days behind count for him, days as the favorite against —
        # each day weighted by how little of the week was left (2026-11-08: 7 ÷ days left, Monday ×1 … Saturday ×3.5),
        # so 30% on Saturday counts far more than 30% on Monday.
        keep = [i for i in range(len(days)) if days[i] != w["end"].isoformat()]
        wt = {i: 7 / max(1, (w["end"] - date.fromisoformat(days[i])).days + 1) for i in keep}
        if not keep:
            continue
        lo_i = min(keep, key=lambda i: cur_[i])
        below = sum(0.5 - cur_[i] for i in keep if cur_[i] < 0.5)
        net = sum(wt[i] * (0.5 - cur_[i]) for i in keep)
        # and behind more than ahead once weighted (2026-11-08: Deco, 15% on Monday then the favorite Thu–Sat, isn't
        # an improbable win)
        if cur_[lo_i] < 0.5 and below >= IMP_AREA and net > 0:
            imp.append({"winner": a if a_won else b, "loser": b if a_won else a, "curve": cur_, "days": days, "low": round(cur_[lo_i], 3),
                        "low_date": days[lo_i], "score": round(net, 3), "now": w["end"] >= today})
    imp.sort(key=lambda x: -x["score"])
    buzz = []
    for a, b in pairs:
        win, lose = (a, b) if score[a] > score[b] else (b, a)
        ws = round(sum(e["sat"] for e in starters if e["team_id"] == win), 1)
        ls = round(sum(e["sat"] for e in starters if e["team_id"] == lose), 1)
        mine = [e for e in starters if e["team_id"] == win]
        if ws < ls and score[win] > score[lose] and not any(e["only_sun"] for e in mine):
            risers = sorted(({**card(e), "before": e["sat"]} for e in mine if e["score"] > e["sat"]), key=lambda x: -(x["score"] - x["before"]))[:3]
            buzz.append({"winner": win, "loser": lose, "sat": [ws, ls], "final": [score[win], score[lose]], "risers": risers})
    if buzz:
        awards["buzzer"] = max(buzz, key=lambda x: x["sat"][1] - x["sat"][0])
    # one matchup, one comeback award (2026-11-01): the Buzzer Beater's matchup passes Improbable win to the next
    bz = awards.get("buzzer")
    imp = [x for x in imp if not (bz and x["winner"] == bz["winner"] and x["loser"] == bz["loser"])]
    if imp:
        awards["improbable"] = imp[0]
    # pickups (2026-10-25): every add that locked into this week's lineup, made since the last week ended (week 1: since
    # the draft) — a pickup who started ranks ahead of one on the bench, then by his points; the drop made in the same
    # move (if any) is shown with the difference, negative or not
    prev_end = next((x["end"] for x in weeks if x["week"] == week_no - 1), None)
    cur.execute("""SELECT id, team_id, kind, entity_id, at, asof, via, undone FROM fantasy_transactions WHERE scenario = %s AND asof <= %s
                   AND (%s::date IS NULL OR asof > %s) AND kind IN ('add', 'drop') ORDER BY at""", (scenario, w["end"], prev_end, prev_end))
    moves = cur.fetchall()
    # drops from the week before too, for pairing only (2026-11-15: nola dropped Dosunmu Sat Nov 7, added Garland Mon
    # Nov 9 — week 4's add read as replacing Butler on IR): an add can pair with the team's latest drop before it when
    # no other add came in between
    prev2_end = next((x["end"] for x in weeks if x["week"] == week_no - 2), None)
    cur.execute("""SELECT id, team_id, kind, entity_id, at, asof, via, undone FROM fantasy_transactions WHERE scenario = %s
                   AND kind IN ('add', 'drop') AND %s::date IS NOT NULL AND asof <= %s AND (%s::date IS NULL OR asof > %s) ORDER BY at""",
                (scenario, prev_end, prev_end, prev2_end, prev2_end))
    earlier = cur.fetchall()
    from .transactions import ghosts
    _ghost = ghosts(moves)  # the Transaction Log's ghosts (add + drop before a lock) aren't moves here either
    moves = [m for m in moves if m["id"] not in _ghost]
    _eg = ghosts(earlier)
    earlier = [m for m in earlier if m["id"] not in _eg]
    in_week = {(t, e["id"]) for (t, wn), es in lineups.items() if wn == week_no for e in es}
    slot_in_week = {(t, e["id"]): e["slot"] for (t, wn), es in lineups.items() if wn == week_no for e in es}

    def ent(eid):
        gs = games.get(eid, [])
        kind = "nba_team" if gs and gs[0].get("facts") else "player"
        cur.execute("SELECT name FROM fantasy_players WHERE id = %s", (eid,))
        r = cur.fetchone()
        if not r:
            cur.execute("SELECT name FROM fantasy_nba_teams WHERE id = %s", (eid,))
            r = cur.fetchone()
            kind = "nba_team" if r else kind
        return {"id": eid, "kind": kind, "name": r["name"] if r else eid, "nba_team": (gs[0]["team"] if gs else (eid if kind == "nba_team" else None)),
                "score": _wk(rules, kind, gs)}
    # a period = the time between one week's roster lock and the next: an add and a drop by the same team inside one
    # period are linked (2026-10-25)
    from .lineup import first_lock
    locks = sorted(datetime.fromisoformat(fl["at"]) for fl in (first_lock(cur, season, x) for x in weeks) if fl and fl.get("at"))
    period = lambda t: sum(1 for L in locks if t >= L)
    # a drop made in the same move as an add (same team, within a few seconds) belongs to that add
    own = {}
    for d in moves:
        if d["kind"] == "drop":
            mate = min((a for a in moves if a["kind"] == "add" and a["team_id"] == d["team_id"]
                        and abs((a["at"] - d["at"]).total_seconds()) <= 5), key=lambda a: abs((a["at"] - d["at"]).total_seconds()), default=None)
            if mate:
                own[id(d)] = mate["id"]
    room = sum(n for s, n in league_settings(cur, scenario)["roster_slots"].items() if s != "IR")  # roster spots, IR aside
    picks = []
    considered = []  # preview only: every add and what happened to it
    used = set()  # each drop pairs with one add
    for mv in moves:
        if mv["kind"] != "add":
            continue
        if (mv["team_id"], mv["entity_id"]) not in in_week:
            considered.append({"team_id": mv["team_id"], "id": mv["entity_id"], "why": "not in this week's lineup"})
            continue
        ad = ent(mv["entity_id"])
        # the drop it replaced, same team and kind (player for player, NBA team for NBA team): the one made in the same
        # move; else, of the drops no other add's move made (2026-11-01: SAJ's Harper claim had taken the George drop
        # that came with Dosunmu), the nearest in time in the same period, else the latest one before it
        cands = [d for d in moves if d["kind"] == "drop" and d["team_id"] == mv["team_id"] and id(d) not in used
                 and ent(d["entity_id"])["kind"] == ad["kind"] and own.get(id(d), mv["id"]) == mv["id"]]
        gap = lambda d: abs((d["at"] - mv["at"]).total_seconds())
        drop = (min((d for d in cands if own.get(id(d)) == mv["id"]), key=gap, default=None)
                or min((d for d in cands if period(d["at"]) == period(mv["at"])), key=gap, default=None)
                or max((d for d in cands if d["at"] <= mv["at"]), key=lambda d: d["at"], default=None))
        if not drop:  # the week before: his team's latest drop of the same kind with no add of that kind after it
            adds_before = [x for x in earlier + moves if x["kind"] == "add" and x["team_id"] == mv["team_id"] and x["at"] < mv["at"]
                           and ent(x["entity_id"])["kind"] == ad["kind"]]
            prior = [d for d in earlier if d["kind"] == "drop" and d["team_id"] == mv["team_id"] and id(d) not in used
                     and ent(d["entity_id"])["kind"] == ad["kind"] and not any(x["at"] > d["at"] for x in adds_before)]
            drop = max(prior, key=lambda d: d["at"], default=None)
        if drop:
            used.add(id(drop))
            dr = ent(drop["entity_id"])
        else:
            # no drop: the spot came from moving someone to IR this week — he replaced that player (Bridges for Dybantsa,
            # George for Butler in week 1). Only a player who wasn't on IR the week before (2026-11-15: Garland, week 4,
            # read as replacing Butler, on IR since the draft); otherwise it's an open spot: shown with no one replaced,
            # his own points as the gain (2026-11-15, was left out)
            was_ir = {e["id"] for e in lineups.get((mv["team_id"], week_no - 1), []) if e["slot"] == "IR"}
            ir = next((e for e in lineups.get((mv["team_id"], week_no), []) if e["slot"] == "IR" and ("ir", e["id"]) not in used
                       and e["id"] not in was_ir and ent(e["id"])["kind"] == ad["kind"]), None)
            # else the one he pushed to the bench: same kind, started for that team last week, on its bench this week
            # (2026-11-29: Mits dropped Davion Mitchell for the Grizzlies, who took OKC's team spot — read as an open
            # spot; a player can't play the team spot, so the Grizzlies replaced OKC)
            benched = None
            if not ir and slot_in_week.get((mv["team_id"], mv["entity_id"])) in STARTER:
                was_on = {e["id"] for e in lineups.get((mv["team_id"], week_no - 1), []) if e["slot"] in STARTER}
                benched = next((e for e in lineups.get((mv["team_id"], week_no), []) if e["slot"] == "BENCH" and e["id"] in was_on
                                and ("bench", e["id"]) not in used and ent(e["id"])["kind"] == ad["kind"]), None)
            if ir:
                used.add(("ir", ir["id"]))
                dr = {**ent(ir["id"]), "ir": True}  # moved to IR, not dropped
            elif benched:
                used.add(("bench", benched["id"]))
                dr = {**ent(benched["id"]), "benched": True}  # sent to the bench, not dropped
            elif len([e for e in lineups.get((mv["team_id"], week_no - 1), []) if e["slot"] != "IR"]) < room \
                    or (mv["team_id"], week_no - 1) not in lineups:
                dr = None  # a real open spot: the team had an empty roster spot the week before
            else:
                # 2026-11-29: no open spot without an empty roster spot the week before — he replaced the drop he
                # came with (any kind), else the team's latest unpaired drop; with neither, he's left out
                anyk = [d for d in moves + earlier if d["kind"] == "drop" and d["team_id"] == mv["team_id"] and id(d) not in used
                        and own.get(id(d), mv["id"]) == mv["id"] and d["at"] <= mv["at"] + timedelta(seconds=5)]
                drop = (next((d for d in anyk if own.get(id(d)) == mv["id"]), None)
                        or max(anyk, key=lambda d: d["at"], default=None))
                if not drop:
                    considered.append({"team_id": mv["team_id"], "id": mv["entity_id"], "why": "no drop and no empty spot the week before"})
                    continue
                used.add(id(drop))
                dr = ent(drop["entity_id"])
        if dr and ad["score"] <= dr["score"]:
            considered.append({"team_id": mv["team_id"], "id": mv["entity_id"], "why": f"{ad['score']} <= {dr['name']} {dr['score']}"})
            continue  # a pickup of the week beats who he replaced
        started = slot_in_week.get((mv["team_id"], mv["entity_id"])) in STARTER
        picks.append({"team_id": mv["team_id"], "added": ad, "dropped": dr, "gain": round(ad["score"] - dr["score"], 1) if dr else round(ad["score"], 1),
                      "started": started})
    if picks:
        awards["pickups"] = sorted(picks, key=lambda x: (not x["started"], -x["gain"]))[:3]  # started first, then the gain
    # standings after this week, and games behind each of the last 5 weeks (2026-12-13)
    rec = {t: {"w": 0, "l": 0, "t": 0, "pf": 0.0, "pa": 0.0} for t in teams}
    hist = []
    for x in res["weeks"]:
        if x["kind"] != "regular" or (x["status"] != "final" and not (preview and x["week"] == week_no)) or x["week"] > week_no:
            continue
        for m in x["matchups"]:
            a, b = m["home"], m["away"]
            for me, op in ((a, b), (b, a)):
                r = rec.setdefault(me["team"]["id"], {"w": 0, "l": 0, "t": 0, "pf": 0.0, "pa": 0.0})
                r["pf"] += me["score"]; r["pa"] += op["score"]
                r["w" if me["score"] > op["score"] else "l" if me["score"] < op["score"] else "t"] += 1
        lead = max(rec.values(), key=lambda r: (r["w"] + r["t"] / 2) - (r["l"] + r["t"] / 2))
        hist.append({"week": x["week"], "gb": {t: ((lead["w"] - r["w"]) + (r["l"] - lead["l"])) / 2 for t, r in rec.items()},
                     "pf": {t: r["pf"] for t, r in rec.items()},
                     "rank": {t: i + 1 for i, t in enumerate(sorted(rec, key=lambda t: (-(rec[t]["w"] + rec[t]["t"] / 2), -rec[t]["pf"])))}})
    standings = [{"team_id": t, "rank": hist[-1]["rank"][t], "prev": hist[-2]["rank"][t] if len(hist) > 1 else None,
                  "w": r["w"], "l": r["l"], "t": r["t"], "pf": round(r["pf"], 1), "pa": round(r["pa"], 1)}
                 for t, r in sorted(rec.items(), key=lambda kv: hist[-1]["rank"][kv[0]])]
    return {"week": week_no, "label": w["label"], "start": w["start"].isoformat(), "end": w["end"].isoformat(), "teams": teams,
            "scores": score, "best": order[0], "worst": order[-1], "biggest": margins[0] if margins else None, "closest": margins[-1] if margins else None, "faces": faces,
            "players": potw, "free_agents": fa, "free_agents_no_clutch": fa_nc, "versus": versus, "awards": awards, "standings": standings, "gb": hist[-5:],
            "labels": {c["id"]: c["label"] for side in ("player", "team") for c in rules[side]["components"]},
            **({"pickups_considered": considered} if explain else {})}


def draft_value(cur, scenario: str, draft: dict | None) -> dict | None:
    """Draft Value, live (2026-10-30): every regular-season week that has started, the current one with its games so far
    (box scores land during games), up to the schedule's last regular-season week. Each pick's actual points added a week — his weekly scores while he was the drafting
    team's, minus the draft's replacement player's over the same weeks — next to the draft-day projection. A dropped
    pick counts only through the week he left; the dropped pick who did most since is the "biggest regret"."""
    if not draft:
        return None
    lg = engine.league(cur, scenario)
    season, today = lg["season"], engine.as_of(lg)
    weeks = [w for w in engine.weeks_for_league(cur, lg) if w["kind"] == "regular" and w["start"] <= today]
    if not weeks:
        return None
    rules = scoring_mod.league_rules(cur, scenario)
    lineups = etch_mod.week_lineups(cur, scenario, season, engine.weeks_for_league(cur, lg), today)
    games = _games(cur, season, weeks[0]["start"], weeks[-1]["end"], rules)
    def weekly_scores(eid, kind):
        out = {}
        for w in weeks:
            gs = [g for g in games.get(eid, []) if w["start"].isoformat() <= g["date"] <= w["end"].isoformat()]
            out[w["week"]] = _wk(rules, kind, gs)
        return out
    # replacement level each week (2026-11-08, commissioner): one starter per team at each spot, so the league's 12
    # best G / F / C / TM are taken, then the Flex takes the next 12 best players of any position; replacement = the
    # average of the next 12 best weekly scores left at the position — not the one player named replacement on draft day (Brandon Ingram, F, hasn't played: every forward read
    # his raw score as "above")
    cur.execute("SELECT id, position FROM fantasy_players")
    pos_of = {r["id"]: r["position"] for r in cur.fetchall()}
    for eid, gs in games.items():
        if gs and gs[0].get("facts"):
            pos_of[eid] = "TEAM"
    n_teams = len(draft["teams"])
    level = {pos: {} for pos in draft["replacement"]}
    for w in weeks:
        by_pos = {}
        for eid, gs in games.items():
            pos = pos_of.get(eid)
            if pos in level:
                by_pos.setdefault(pos, []).append(_wk(rules, "nba_team" if pos == "TEAM" else "player",
                                                      [g for g in gs if w["start"].isoformat() <= g["date"] <= w["end"].isoformat()]))
        left = {pos: sorted(v, reverse=True)[n_teams:] for pos, v in by_pos.items()}   # each spot's 12 best are starters
        # then the Flex: the next 12 best players of any position are taken too
        flex = sorted(((v, pos, i) for pos, vs in left.items() if pos != "TEAM" for i, v in enumerate(vs)), reverse=True)[:n_teams]
        gone = {}
        for _, pos, i in flex:
            gone[pos] = max(gone.get(pos, 0), i + 1)
        for pos in level:
            rest = left.get(pos, [])[gone.get(pos, 0):][:n_teams]
            level[pos][w["week"]] = sum(rest) / len(rest) if rest else 0.0   # the average of the next 12 at the spot
    repl = {pos: (r, level[pos]) for pos, r in draft["replacement"].items()}
    rows, regret = [], []
    for p in draft["picks"]:
        mine = [w["week"] for w in weeks if any(e["id"] == p["id"] for e in lineups.get((p["team_id"], w["week"]), []))]
        ws = weekly_scores(p["id"], p["kind"])
        r = repl.get(p["pos"])
        if mine:
            avg = sum(ws[x] for x in mine) / len(mine)
            ravg = sum(r[1][x] for x in mine) / len(mine) if r else 0
            actual = round(avg - ravg, 1)
        else:
            actual = None
        left = None if len(mine) == len(weeks) else (max(mine) if mine else 0)
        # fantasy points a week, whoever had him (2026-11-10: the bid-vs-points chart): finished weeks only, so the week in
        # progress doesn't pull everyone down; before Week 1 ends, the week so far
        done = [w["week"] for w in weeks if w["end"] < today] or [w["week"] for w in weeks]
        rows.append({**{k: p[k] for k in ("id", "kind", "name", "pos", "nba_team", "team_id", "slot", "price", "pick_no", "added")},
                     "actual": actual, "weeks": len(mine), "left_week": left,
                     # a week = the weeks he played only (2026-11-17: Jalen Williams, one game then out, read 5.1 a week
                     # with his missed weeks as zeros; the total chart is where missing time counts)
                     "fp_wk": (lambda pl: round(sum(pl) / len(pl), 1) if pl else None)([ws[x] for x in done if ws[x]]),
                     "fp_tot": round(sum(ws[x] for x in done), 1)})  # 2026-11-17: the chart shows the total
        if left is not None:
            after = [w["week"] for w in weeks if w["week"] > left]
            if after:
                # since he left, in the page's unit (2026-10-30): points added a week over the draft's replacement at
                # his spot, same weeks; ranked by the weekly number (2026-10-31)
                added = sum(ws[x] - (r[1][x] if r else 0) for x in after)
                regret.append({"id": p["id"], "team_id": p["team_id"], "left_week": left, "weeks_since": len(after),
                               "since": round(sum(ws[x] for x in after), 1), "added_since": round(added, 1),
                               "added_wk": round(added / len(after), 1)})
    by_team = {}
    for r_ in rows:
        if r_["slot"] not in ("BENCH", "IR") and r_["actual"] is not None:
            by_team[r_["team_id"]] = round(by_team.get(r_["team_id"], 0) + r_["actual"], 1)
    teams = [{**t, "actual": by_team.get(t["id"], 0.0)} for t in draft["teams"]]
    teams.sort(key=lambda t: -t["actual"])
    done = [w["week"] for w in weeks if w["end"] < today] or [w["week"] for w in weeks]
    return {"type": draft["type"], "teams": teams, "picks": rows,
            # replacement level's total at each spot over fp_tot's weeks (2026-11-17: the bid-vs-points chart shades below it)
            "repl_tot": {pos: round(sum(level[pos][x] for x in done), 1) for pos in level} if done else {},
            "wk_played": True,  # fp_wk over weeks played (2026-11-17); an older saved copy is rebuilt once
            "repl_wk": {pos: round(sum(level[pos][x] for x in done) / len(done), 1) for pos in level} if done else {},
            "regret": max(regret, key=lambda x: x["added_since"]) if regret else None,
            # dropped picks, most points above replacement a week since he left first (2026-10-31: the Biggest regrets
            # list, ranked by the number it shows; left_week 0 = dropped before Week 1)
            "regrets": sorted(regret, key=lambda x: -x["added_wk"])[:8]}


def week_ready(cur, lg: dict, w: dict) -> bool:
    """When a week's recap can be made (2026-10-25): once every NBA game of the week is final (Best free agents needs all of
    them, not just the fantasy teams' games), or at 2 AM Central the Monday after if some game still isn't marked final.
    A league on a sim date: once the week is over."""
    today = engine.as_of(lg)
    if w["start"] > today:
        return False
    if lg.get("sim_date"):
        return w["end"] < today
    from backend.config import CENTRAL
    now = datetime.now(CENTRAL)
    if now >= datetime.combine(w["end"] + timedelta(days=1), datetime.min.time().replace(hour=2), tzinfo=CENTRAL):
        return True
    cur.execute("""SELECT count(*) AS n, count(*) FILTER (WHERE status <> 'final') AS open FROM nba_games
                   WHERE season = %s AND game_type = 'regular' AND missing_since IS NULL AND game_date BETWEEN %s AND %s""",
                (lg["season"], w["start"], w["end"]))
    r = cur.fetchone()
    return bool(r["n"]) and r["open"] == 0 and today >= w["end"]


def preview_week(cur, lg: dict) -> dict | None:
    """The week under way, for the commissioner's preview (2026-10-31; noon since 2026-11-07): from noon Central the Saturday before it ends
    until its recap is ready. A league on a sim date: from that Saturday."""
    today = engine.as_of(lg)
    w = next((x for x in engine.weeks_for_league(cur, lg) if x["kind"] == "regular" and x["start"] <= today <= x["end"]), None)
    if not w or week_ready(cur, lg, w):
        return None
    sat = w["end"] - timedelta(days=1)
    if lg.get("sim_date"):
        open_ = today >= sat
    else:
        from backend.config import CENTRAL
        open_ = datetime.now(CENTRAL) >= datetime.combine(sat, datetime.min.time().replace(hour=12), tzinfo=CENTRAL)
    return {"week": w["week"], "label": w["label"]} if open_ else None


# Kept (2026-11-01: the Recap tab took ~5 s, the commissioner's preview ~11 s — Draft Value and the preview are rebuilt
# from every game each time). Fresh for KEPT_FRESH seconds; older → the saved copy at once, rebuilt in the background.
KEPT_FRESH = 300
_KEPT: dict = {}
_KEPT_BUSY: set = set()
_KEPT_LOCK = threading.Lock()


def kept(key, build, cur):
    hit = _KEPT.get(key)
    if hit is None:
        out = build(cur)
        _KEPT[key] = (time.time(), out)
        return out
    if time.time() - hit[0] >= KEPT_FRESH:
        with _KEPT_LOCK:
            if key not in _KEPT_BUSY:
                _KEPT_BUSY.add(key)
                threading.Thread(target=_rekeep, args=(key, build), daemon=True).start()
    return hit[1]


def _rekeep(key, build):
    from backend.db import get_db
    try:
        conn = get_db()
        try:
            with conn.cursor() as c:
                out = build(c)
            conn.commit()
            _KEPT[key] = (time.time(), out)
        finally:
            conn.close()
    finally:
        _KEPT_BUSY.discard(key)


def saved_value(cur, scenario: str, draft) -> dict | None:
    """Draft Value as saved by the nightly job (2026-11-01: never built on a page visit); built and saved if missing."""
    cur.execute("SELECT data FROM fantasy_recaps WHERE scenario = %s AND kind = 'value' AND week = 0", (scenario,))
    row = cur.fetchone()
    # a copy saved before fp_wk (2026-11-10) or repl_tot (2026-11-17) existed is rebuilt once
    if row and row["data"] and row["data"].get("picks") and ("fp_wk" not in row["data"]["picks"][0] or "repl_tot" not in row["data"] or not row["data"].get("wk_played")):
        row = None
    return row["data"] if row else save_value(cur, scenario, draft)


def save_value(cur, scenario: str, draft=None) -> dict | None:
    if draft is None:
        cur.execute("SELECT data FROM fantasy_recaps WHERE scenario = %s AND kind = 'draft' AND week = 0", (scenario,))
        row = cur.fetchone()
        draft = row["data"] if row else None
    v = draft_value(cur, scenario, draft)
    cur.execute("""INSERT INTO fantasy_recaps (scenario, kind, week, data) VALUES (%s, 'value', 0, %s)
                   ON CONFLICT (scenario, kind, week) DO UPDATE SET data = EXCLUDED.data, built_at = now()""",
                (scenario, json.dumps(v)))
    return v


def nightly_save() -> dict:
    """After the nightly box scores (scheduler): the live league's Draft Value through last night's games."""
    from backend.db import get_db
    conn = get_db()
    try:
        with conn.cursor() as cur:
            v = save_value(cur, "live")
        conn.commit()
        return {"value": bool(v)}
    finally:
        conn.close()


def recap(cur, scenario: str, preview: bool = False, admin: bool = False) -> dict:
    """What the Recap page can show. Draft Grades: the frozen copy (made at draft completion; made now if missing);
    a test league can preview from its current rosters. Draft Value is live from Week 1's start; weeks come once each is over."""
    cur.execute("SELECT status FROM fantasy_drafts WHERE scenario = %s", (scenario,))
    d = cur.fetchone()
    cur.execute("SELECT data FROM fantasy_recaps WHERE scenario = %s AND kind = 'draft' AND week = 0", (scenario,))
    row = cur.fetchone()
    draft = row["data"] if row else None
    if draft is None and d and d["status"] == "complete":
        draft = freeze_draft(cur, scenario)
    if draft is None and preview:
        draft = build_draft(cur, scenario)
    lg = engine.league(cur, scenario)
    today = engine.as_of(lg)
    done = [w for w in engine.weeks_for_league(cur, lg) if w["kind"] == "regular" and week_ready(cur, lg, w)]
    def card(w):
        """A week's index card (2026-10-25: the same three rows as Draft Grades): best team, worst team, top player."""
        out = {"week": w["week"], "label": w["label"]}
        try:
            r = week_recap(cur, scenario, w["week"])
        except Exception:  # noqa: BLE001 — the card just shows without rows
            r = None
        if r:
            T, sc = r["teams"], r["scores"]
            out["best"] = {"team": T[r["best"]], "score": sc[r["best"]]}
            out["worst"] = {"team": T[r["worst"]], "score": sc[r["worst"]]}
            top = max(r.get("players") or [], key=lambda e: e.get("score") or 0, default=None)
            if top:
                out["star"] = {k: top.get(k) for k in ("id", "kind", "name", "nba_team", "score", "team_id")}
                out["star"]["team"] = T.get(top.get("team_id"))
        return out
    value = saved_value(cur, scenario, draft) if scenario == "live" else kept(("value", scenario, today), lambda c: draft_value(c, scenario, draft), cur)
    return {"draft": draft, "value": value,
            "weeks": [card(w) for w in done],
            # commissioner only: this week's recap as it stands (GET /admin/recap/preview/{week}), never saved
            "preview": preview_week(cur, lg) if admin else None}


def week_recap(cur, scenario: str, week_no: int) -> dict | None:
    """A finished week's report; frozen the first time it's built (stat corrections after don't rewrite it)."""
    cur.execute("SELECT data FROM fantasy_recaps WHERE scenario = %s AND kind = 'week' AND week = %s", (scenario, week_no))
    row = cur.fetchone()
    if row:
        return row["data"]
    lg = engine.league(cur, scenario)
    w = next((x for x in engine.weeks_for_league(cur, lg) if x["week"] == week_no and x["kind"] == "regular"), None)
    if not w or not week_ready(cur, lg, w):
        return None
    data = weekly(cur, scenario, week_no, preview=w["end"] >= engine.as_of(lg))  # every game final before midnight: made then
    if data:
        cur.execute("""INSERT INTO fantasy_recaps (scenario, kind, week, data) VALUES (%s, 'week', %s, %s) ON CONFLICT DO NOTHING""",
                    (scenario, week_no, json.dumps(data)))
    return data


def restat_week(cur, scenario: str, week_no: int) -> dict:
    """The one way to unfreeze a finished week, after a stat correction (2026-10-26, clutch recount): rebuild its recap
    and refill the projection check's actuals. Returns the old recap. Saved pre-week projections stay as they were."""
    from . import projection_log
    cur.execute("DELETE FROM fantasy_recaps WHERE scenario = %s AND kind = 'week' AND week = %s RETURNING data", (scenario, week_no))
    old = cur.fetchone()
    cur.execute("UPDATE fantasy_projection_log SET filled_at = NULL WHERE scenario = %s AND week = %s", (scenario, week_no))
    filled = projection_log.fill_weeks(cur, scenario)
    return {"old_recap": old["data"] if old else None, "recap": week_recap(cur, scenario, week_no), "filled": filled}
