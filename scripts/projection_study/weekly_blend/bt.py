# Backtest: predict each player's week w from finished weeks only (as of Monday 12:00 am). Fit '24+'25, test '26+'27.
import numpy as np, pandas as pd, itertools, sys
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/"
g = pd.read_pickle(D + "games.pkl"); pr = pd.read_pickle(D + "priors.pkl")
g = g[g["min"] > 0]
KN = {1: 0, 2: .564, 3: .846, 4: 1.029, 5: 1.163}
SEAS = ["2023-24", "2024-25", "2025-26", "2026-27"]
W = 26
data = {}  # season -> list of (pid, pre, S[W], N[W], games list by week, cv-pool last season tail)
for s in SEAS:
    gs = g[g.season == s]; prev = SEAS[SEAS.index(s) - 1] if s != "2023-24" else "2022-23"
    gp = g[g.season == prev]; lastwk = gp.week.max()
    tail = gp[gp.week > lastwk - 20].groupby("pid").fp.apply(list).to_dict()
    pre = pr[(pr.season == s) & pr.pre.notna()].set_index("pid").pre.to_dict()
    for pid, x in gs.groupby("pid"):
        if pid not in pre: continue
        Sm = np.zeros(W + 1); Nm = np.zeros(W + 1); bw = {}
        for wk, y in x.groupby("week"):
            Sm[wk] = y.fp.sum(); Nm[wk] = len(y); bw[wk] = (y.fp.mean(), y.fp.max(), len(y), list(y.fp))
        data.setdefault(s, []).append((pid, pre[pid], Sm, Nm, bw, tail.get(pid, [])))
def rows(season, lastw=None):
    for pid, pre, Sm, Nm, bw, tail in data[season]:
        for w in range(2, (lastw or W) + 1):
            if w not in bw: continue
            yield pid, pre, Sm, Nm, bw, tail, w
def cv_of(Sm, Nm, bw, tail, w):
    pool = list(tail[-60:]) + [v for j in range(1, w) if j in bw for v in bw[j][3]]
    pool = pool[-60:]
    if len(pool) < 10: return 0.45
    m = np.mean(pool); return float(np.std(pool) / m) if m > 0 else 0.45
# precompute rows
R = {}
for s in SEAS:
    lst = []
    for pid, pre, Sm, Nm, bw, tail, w in rows(s):
        lst.append(dict(pid=pid, pre=pre, Sm=Sm, Nm=Nm, w=w, avg=bw[w][0], best=bw[w][1], n=bw[w][2], cv=cv_of(Sm, Nm, bw, tail, w)))
    R[s] = lst
    print(s, "player-weeks", len(lst), flush=True)
def score(f, s, top=False):
    e1 = []; e2 = []
    for r in R[s]:
        if top and r["pre"] < 20: continue
        lv = f(r)
        e1.append(r["avg"] - lv)
        e2.append(r["best"] - lv * (1 + KN.get(min(r["n"], 5), 1.16) * r["cv"]))
    e1 = np.array(e1); e2 = np.array(e2)
    return dict(avgMAE=np.abs(e1).mean(), bestMAE=np.abs(e2).mean(), bestBias=e2.mean(), n=len(e1))
