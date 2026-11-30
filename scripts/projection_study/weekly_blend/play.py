# Chance he plays 1+ game in a week, from box scores: as of Monday, q = share of his team's last 20 games he played,
# streak = his team's last games in a row he missed (cap 6), k = his team's games that week. '24-'26 fit, '27 check.
import numpy as np, pandas as pd, psycopg2, psycopg2.extras, pickle
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/"
c = psycopg2.connect(host="127.0.0.1", port=5499, user="postgres", dbname="prodcopy"); cur = c.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
cur.execute("""SELECT g.season, g.game_id, g.game_date d, g.home_team h, g.away_team a FROM nba_games g
               WHERE g.game_type='regular' AND g.season >= '2023-24' AND g.season <> 'test-live' AND g.status='final' ORDER BY g.game_date""")
G = pd.DataFrame(cur.fetchall())
cur.execute("""SELECT pg.game_id, pg.player_id pid, pg.team, pg.minutes::float m FROM nba_player_games pg JOIN nba_games g USING (game_id)
               WHERE g.game_type='regular' AND g.season >= '2023-24' AND g.season <> 'test-live'""")
P = pd.DataFrame(cur.fetchall()); P["pid"] = P.pid.astype(str)
pri = pd.read_pickle(D + "priors.pkl"); pri = pri[pri.pre.notna()]
rows = []
for s, gs in G.groupby("season"):
    op = gs.d.min(); mon0 = op - pd.Timedelta(days=op.weekday())
    gs = gs.assign(week=[(d - mon0).days // 7 + 1 for d in gs.d])
    pl = P[P.game_id.isin(gs.game_id)]
    played = set(zip(pl[pl.m > 0].game_id, pl[pl.m > 0].pid))
    # team schedule
    sched = {}
    for r in gs.itertuples():
        for t in (r.h, r.a): sched.setdefault(t, []).append((r.d, r.week, r.game_id))
    # each player's team = team on his most recent box score line (any minutes) before the week
    lines = pl.merge(gs[["game_id", "d", "week"]], on="game_id").sort_values("d")
    pool = set(pri[pri.season == s].pid)
    for pid, x in lines.groupby("pid"):
        if pid not in pool: continue
        x = x.reset_index(drop=True)
        for w in range(2, gs.week.max() + 1):
            before = x[x.week < w]
            if before.empty: continue
            team = before.team.iloc[-1]
            tg = [g for g in sched.get(team, []) if g[1] < w][-20:]
            if len(tg) < 5: continue
            q = np.mean([(gid, pid) in played for _, _, gid in tg])
            streak = 0
            for _, _, gid in reversed(tg):
                if (gid, pid) in played: break
                streak += 1
            wk = [g for g in sched.get(team, []) if g[1] == w]
            if not wk: continue
            out = int(any((gid, pid) in played for _, _, gid in wk)) or int(((x.week == w) & (x.m > 0)).any())
            rows.append(dict(season=s, pid=pid, w=w, q=q, streak=min(streak, 6), k=len(wk), out=out))
    print(s, len(rows), flush=True)
df = pd.DataFrame(rows); df.to_pickle(D + "play_rows.pkl")
