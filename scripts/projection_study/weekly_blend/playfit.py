import pandas as pd, numpy as np
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/"
df = pd.read_pickle(D + "play_rows.pkl")
def X(d):
    lq = np.log(d.q.clip(.03, .97) / (1 - d.q.clip(.03, .97)))
    cols = [np.ones(len(d)), lq, (d.k - 3).clip(-2, 2)]
    for s in range(1, 7): cols.append((d.streak == s).astype(float))
    cols.append(lq * (d.streak == 0))
    return np.column_stack(cols)
def fit(d):
    A, y = X(d), d.out.to_numpy(float); b = np.zeros(A.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-A @ b)); W = p * (1 - p) + 1e-9
        b += np.linalg.solve(A.T @ (A * W[:, None]) + 1e-6 * np.eye(len(b)), A.T @ (y - p))
    return b
fitd = df[df.season < "2026-27"]; test = df[df.season == "2026-27"]
b = fit(fitd); print("coefs", np.round(b, 4).tolist())
MS = {0: 0.879, 1: 0.481, 2: 0.359, 3: 0.312, 4: 0.271, 5: 0.230, 6: 0.154}
def cur(r):
    q = r.q; sc = q / MS[0]
    if r.streak == 0: return 1 - (1 - q) ** r.k
    ps = [min(1, MS[min(r.streak + i, 6)] * sc) for i in range(r.k)] if r.streak > 2 else [min(1, MS[r.streak] * sc)] + [q] * (r.k - 1)
    return 1 - np.prod([1 - p for p in ps])
for nm, d in (("fit '24-'26", fitd), ("check '27", test)):
    p = 1 / (1 + np.exp(-X(d) @ b)); c = d.apply(cur, axis=1)
    ll = lambda pp: -np.mean(d.out * np.log(np.clip(pp, 1e-4, 1 - 1e-4)) + (1 - d.out) * np.log(np.clip(1 - pp, 1e-4, 1 - 1e-4)))
    print(nm, "log loss current", round(ll(c), 4), "new", round(ll(p), 4), "| Brier current", round(np.mean((c - d.out) ** 2), 4), "new", round(np.mean((p - d.out) ** 2), 4))
    bins = [0, .3, .5, .7, .8, .9, .95, .98, 1.01]
    for lab, pp in (("current", c), ("new", p)):
        cut = pd.cut(pp, bins, right=False)
        t = d.assign(pp=pp, b=cut).groupby("b", observed=True).agg(n=("out", "size"), said=("pp", "mean"), played=("out", "mean"))
        print("  ", lab, " | ".join(f"{r.said:.0%}->{r.played:.0%} ({r.n})" for r in t.itertuples()))
np.save(D + "play_coef.npy", b)
