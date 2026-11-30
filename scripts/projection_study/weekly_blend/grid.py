exec(open("/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/bt.py").read())
import numpy as np
FIT = ["2023-24", "2024-25"]; TEST = ["2025-26", "2026-27"]
def both(f, seasons, top=False):
    xs = [score(f, s, top) for s in seasons]; n = sum(x["n"] for x in xs)
    return {k: sum(x[k] * x["n"] for x in xs) / n for k in ("avgMAE", "bestMAE", "bestBias")}
def win(r, a, b):  # weeks a..b inclusive
    a = max(1, a); return r["Sm"][a:b + 1].sum(), r["Nm"][a:b + 1].sum()
def current(r):
    s, n = win(r, r["w"] - 3, r["w"] - 1)
    return .25 * r["pre"] + .75 * s / n if n >= 4 else r["pre"]
def fam_B(k, lam):
    def f(r):
        w = r["w"]; j = np.arange(1, w); wt = lam ** (w - 1 - j)
        den = k + (wt * r["Nm"][1:w]).sum()
        return (k * r["pre"] + (wt * r["Sm"][1:w]).sum()) / den if den > 0 else r["pre"]
    return f
def fam_C(k0, N, a, m):
    def f(r):
        w = r["w"]; ss, sn = win(r, 1, w - 1)
        prior = (k0 * r["pre"] + ss) / (k0 + sn) if k0 + sn > 0 else r["pre"]
        rs, rn = win(r, w - N, w - 1)
        return a * prior + (1 - a) * rs / rn if rn >= m else prior
    return f
out = []
print("current FIT", both(current, FIT), "TEST", both(current, TEST), flush=True)
print("preseason only FIT", both(lambda r: r["pre"], FIT), flush=True)
for k in [0, 2, 4, 6, 8, 10, 13, 16, 20, 25, 30, 40]:
    for lam in [1, .97, .94, .9, .85, .8, .75, .7, .6]:
        out.append(("B", k, lam, both(fam_B(k, lam), FIT)))
for k0 in [0, 5, 10, 15, 20, 30, 50, 1e9]:
    for N in [1, 2, 3, 4, 6]:
        for a in [0, .2, .3, .4, .5, .6, .7, .8, 1]:
            out.append(("C", k0, N, a, both(fam_C(k0, N, a, 1), FIT)))
for key in ("bestMAE", "avgMAE"):
    print("== best by", key)
    for o in sorted(out, key=lambda o: o[-1][key])[:8]: print(o[:-1], {k: round(v, 3) for k, v in o[-1].items()})
import pickle; pickle.dump(out, open(D + "grid.pkl", "wb"))
