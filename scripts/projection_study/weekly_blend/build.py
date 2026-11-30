# Backtest data: every regular-season game '24-'27 scored with the site's live rules, fantasy week (Mon-Sun from the
# opener's Monday), and each player's preseason number for that season ('24-'26: projection pipeline + 3-season clutch;
# '27: the site's own PROJ AVG from fantasy_pool).
import json, sys, io, contextlib, runpy, datetime as dt
sys.path.insert(0, "/Users/allan/PycharmProjects/2026_pickem"); sys.path.insert(0, "/Users/allan/PycharmProjects/2026_pickem/scripts/projection_study")
import psycopg2, psycopg2.extras, pandas as pd
from backend.fantasy_2026_27 import scoring, logic
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/"
d = json.load(open(D + "rules.json")); R = scoring.validate({"player": d["player"], "team": d["team"]})
c = psycopg2.connect(host="127.0.0.1", port=5499, user="postgres", dbname="prodcopy"); cur = c.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
cur.execute("""SELECT pg.*, g.game_date FROM nba_player_games pg JOIN nba_games g USING (game_id)
               WHERE g.game_type='regular' AND pg.season IN ('2022-23','2023-24','2024-25','2025-26','2026-27')""")
rows = cur.fetchall(); print("games", len(rows), flush=True)
out = []
for r in rows:
    m = float(r["minutes"] or 0)
    out.append(dict(pid=str(r["player_id"]), season=r["season"], date=r["game_date"], min=m,
                    fp=logic.player_points(r, R) if m > 0 else None, clutch=r["clutch_pts"] or 0))
g = pd.DataFrame(out)
op = g.groupby("season").date.min()
g["week"] = g.apply(lambda x: (x.date - (op[x.season] - dt.timedelta(days=op[x.season].weekday()))).days // 7 + 1, axis=1)
g.to_pickle(D + "proj/games.pkl"); print("weeks", g.groupby("season").week.max().to_dict(), flush=True)
# preseason numbers
seas = ["2022-23", "2023-24", "2024-25", "2025-26"]
from common import clutch_value
pl = g[g["min"] > 0]
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    P = runpy.run_path("/Users/allan/PycharmProjects/2026_pickem/scripts/projection_study/pipeline.py")
pri = []
for tgt in ["2023-24", "2024-25", "2025-26"]:
    prev = [s for s in seas if s < tgt][-3:]
    cl = pl[pl.season.isin(prev)].groupby("pid").agg(c=("clutch", "sum"), n=("clutch", "size"))
    ids = pl[pl.season == tgt].pid.unique()
    for pid in ids:
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                r = P["project"](int(pid), tgt)
        except Exception:
            r = None
        if r is None: continue
        cpg = cl.c.get(pid, 0) / cl.n.get(pid, 1) if pid in cl.index else 0.0
        pri.append(dict(pid=pid, season=tgt, pre=float(r["fp"]) + clutch_value(cpg)))
    print(tgt, "priors", sum(1 for x in pri if x["season"] == tgt), flush=True)
cur.execute("SELECT player_id, proj_avg FROM fantasy_pool WHERE season='2026-27' AND proj_avg IS NOT NULL")
pri += [dict(pid=str(r["player_id"]), season="2026-27", pre=float(r["proj_avg"])) for r in cur.fetchall()]
pd.DataFrame(pri).to_pickle(D + "proj/priors.pkl"); print("done", len(pri))
