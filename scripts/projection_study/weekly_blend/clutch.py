# Which tracked stats predict a player's clutch points? As of each Monday (finished weeks only): predict his clutch
# points per game for the rest of the season (and the next 4 weeks). Fit '24+'25, test '26+'27.
import numpy as np, pandas as pd, psycopg2, psycopg2.extras
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/"
c = psycopg2.connect(host="127.0.0.1", port=5499, user="postgres", dbname="prodcopy"); cur = c.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
cur.execute("""SELECT pg.season, pg.player_id pid, g.game_date d, pg.minutes::float m, pg.pts, pg.fga, pg.fta, pg.fg3m, pg.ast, pg.tov,
               coalesce(pg.clutch_pts,0) cl FROM nba_player_games pg JOIN nba_games g USING (game_id)
               WHERE g.game_type='regular' AND pg.minutes > 0 AND pg.season >= '2022-23' AND pg.season <> 'test-live'""")
g = pd.DataFrame(cur.fetchall()); g["pid"] = g.pid.astype(str)
op = g.groupby("season").d.min()
g["week"] = [(d - (op[s] - pd.Timedelta(days=op[s].weekday()))).days // 7 + 1 for s, d in zip(g.season, g.d)]
SEAS = ["2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
# team close-game share is not a player stat; left out on purpose
st = ["m", "pts", "fga", "fta", "fg3m", "ast", "tov", "cl"]
rows = []
for s in SEAS[1:]:
    prev3 = SEAS[max(0, SEAS.index(s) - 3):SEAS.index(s)]
    h = g[g.season.isin(prev3)].groupby("pid")[st].mean().add_prefix("h_")      # 3 seasons before (preseason clutch)
    hn = g[g.season.isin(prev3)].groupby("pid").size().rename("h_n")
    gs = g[g.season == s]; maxw = gs.week.max()
    for pid, x in gs.groupby("pid"):
        for w in range(3, maxw + 1, 2):
            past, fut = x[x.week < w], x[x.week >= w]
            if len(past) < 3 or len(fut) < 5: continue
            r = dict(season=s, pid=pid, w=w, n_past=len(past), n_fut=len(fut), y=fut.cl.mean(),
                     y4=fut[fut.week < w + 4].cl.mean() if (fut.week < w + 4).any() else np.nan)
            r.update(past[st].mean().add_prefix("s_").to_dict())
            r.update(h.loc[pid].to_dict() if pid in h.index else {f"h_{k}": np.nan for k in st})
            r["h_n"] = hn.get(pid, 0)
            rows.append(r)
df = pd.DataFrame(rows); df.to_pickle(D + "clutch_rows.pkl")
print("rows", len(df), df.groupby("season").size().to_dict(), "league clutch/game", round(g.cl.mean(), 3), "clutch/pts", round(g.cl.sum() / g.pts.sum(), 4))
