# Clutch as noise: blend clutch-free points, add back a flat expected clutch (his 3-season clutch per game, as the
# preseason build does). Graded on the real (clutch-in) best game and on the clutch-free best game.
import numpy as np, pandas as pd, json, psycopg2, psycopg2.extras
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/"
CV = 2.0  # rules: +2 per clutch point
g = pd.read_pickle(D + "games.pkl"); g = g[g["min"] > 0].copy(); g["fpn"] = g.fp - CV * g.clutch
pr = pd.read_pickle(D + "priors.pkl"); pr = pr[pr.pre.notna()]
SEAS = ["2023-24", "2024-25", "2025-26", "2026-27"]; ALL = ["2022-23"] + SEAS
cl = {}
for s in SEAS[:-1]:
    prev = ALL[max(0, ALL.index(s) - 3):ALL.index(s)]
    x = g[g.season.isin(prev)].groupby("pid").clutch.mean()
    for pid, v in x.items(): cl[(s, pid)] = v
c = psycopg2.connect(host="127.0.0.1", port=5499, user="postgres", dbname="prodcopy"); cur = c.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
cur.execute("SELECT player_id, proj_week FROM fantasy_pool WHERE season='2026-27'")
for r in cur.fetchall():
    cl[("2026-27", str(r["player_id"]))] = (r["proj_week"] or {}).get("clutch_pg") or 0.0
KN = {1: 0, 2: .564, 3: .846, 4: 1.029, 5: 1.163}; W = 26
R = {}
for s in SEAS:
    prev = ALL[ALL.index(s) - 1]; gp = g[g.season == prev]; lw = gp.week.max()
    tail = {k: v for k, v in gp[gp.week > lw - 20].groupby("pid")}
    pre = pr[pr.season == s].set_index("pid").pre.to_dict(); lst = []
    for pid, x in g[g.season == s].groupby("pid"):
        if pid not in pre: continue
        cvl = CV * cl.get((s, pid), 0.0)
        S = np.zeros(W + 1); Sn = np.zeros(W + 1); N = np.zeros(W + 1); bw = {}
        for wk, y in x.groupby("week"):
            S[wk], Sn[wk], N[wk] = y.fp.sum(), y.fpn.sum(), len(y); bw[wk] = y
        t = tail.get(pid)
        for w in range(2, W + 1):
            if w not in bw: continue
            parts = ([t] if t is not None else []) + [bw[j] for j in range(1, w) if j in bw]
            pool = pd.concat(parts).tail(60) if parts else g.iloc[:0]
            cvi = float(pool.fp.std(ddof=0) / pool.fp.mean()) if len(pool) >= 10 and pool.fp.mean() > 0 else .45
            cvn = float(pool.fpn.std(ddof=0) / pool.fpn.mean()) if len(pool) >= 10 and pool.fpn.mean() > 0 else .45
            y = bw[w]
            lst.append(dict(pid=pid, w=w, pre=pre[pid], pren=pre[pid] - cvl, cl=cvl, S=S, Sn=Sn, N=N, n=len(y),
                            best=y.fp.max(), bestn=y.fpn.max(), cvi=cvi, cvn=cvn))
    R[s] = lst; print(s, len(lst), flush=True)
def lvl(r, k0, Nw, a, noclutch):
    w = r["w"]; S = r["Sn"] if noclutch else r["S"]; pre = r["pren"] if noclutch else r["pre"]
    ss, sn = S[1:w].sum(), r["N"][1:w].sum()
    prior = (k0 * pre + ss) / (k0 + sn) if k0 + sn > 0 else pre
    rs, rn = S[max(1, w - Nw):w].sum(), r["N"][max(1, w - Nw):w].sum()
    return a * prior + (1 - a) * rs / rn if rn >= 1 else prior
def cur_lvl(r, noclutch):
    w = r["w"]; S = r["Sn"] if noclutch else r["S"]; pre = r["pren"] if noclutch else r["pre"]
    s, n = S[max(1, w - 3):w].sum(), r["N"][max(1, w - 3):w].sum()
    return .25 * pre + .75 * s / n if n >= 4 else pre
def grade(fn, seasons, target):  # fn(r) -> (level, cv, add) ; target 'in' or 'nc'
    e = []
    for s in seasons:
        for r in R[s]:
            L, cv, add = fn(r)
            k = KN.get(min(r["n"], 5), 1.16)
            pred = L * (1 + k * cv) + add
            e.append((r["best"] if target == "in" else r["bestn"]) - pred)
    e = np.array(e); return np.abs(e).mean(), e.mean()
FIT = ["2023-24", "2024-25"]; TEST = ["2025-26", "2026-27"]
import pickle; pickle.dump(R, open(D + "R_nc.pkl", "wb"))
res = []
for k0 in [0, 5, 10, 15, 20, 30, 50]:
    for Nw in [1, 2, 3, 4, 6]:
        for a in [0, .2, .3, .4, .5, .6, .7, .8, 1]:
            res.append((grade(lambda r: (lvl(r, k0, Nw, a, True), r["cvn"], 0), FIT, "nc")[0], k0, Nw, a))
res.sort(); print("top on fit (clutch-free):", [(round(m, 3), k, n, a) for m, k, n, a in res[:6]], flush=True)
b = res[0]
V = {"current": lambda r: (cur_lvl(r, True), r["cvn"], 0),
     "new from before (15/4/.7)": lambda r: (lvl(r, 15, 4, .7, True), r["cvn"], 0),
     f"refit ({b[1]}/{b[2]}/{b[3]})": lambda r: (lvl(r, b[1], b[2], b[3], True), r["cvn"], 0),
     "preseason only": lambda r: (r["pren"], r["cvn"], 0)}
for name, fn in V.items():
    print(name, " | ".join(f"{s[-5:]} {grade(fn, [s], 'nc')[0]:.2f} ({grade(fn, [s], 'nc')[1]:+.2f})" for s in ["2023-24", "2024-25", "2025-26", "2026-27"]), flush=True)
