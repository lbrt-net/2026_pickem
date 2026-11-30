exec(open("/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/grid.py").read().split("out = []")[0])
RK = {}
for s in SEAS:
    rank = pr[(pr.season == s) & pr.pre.notna()].sort_values("pre", ascending=False).pid.tolist()
    RK[s] = {p: i + 1 for i, p in enumerate(rank)}
def mae(f, seasons, lo, hi):
    e = []
    for s in seasons:
        for r in R[s]:
            if lo <= RK[s][r["pid"]] <= hi:
                e.append(abs(r["best"] - f(r) * (1 + KN.get(min(r["n"], 5), 1.16) * r["cv"])))
    return np.mean(e), len(e)
for lo, hi in [(1, 25), (1, 100), (101, 9999)]:
    res = []
    for k0 in [5, 10, 15, 25, 40, 80]:
        for N in [2, 4, 6]:
            for a in [.4, .5, .6, .7, .8, .9]:
                res.append((mae(fam_C(k0, N, a, 1), FIT, lo, hi)[0], k0, N, a))
    res.sort(); b = res[0]
    fb = fam_C(b[1], b[2], b[3], 1); f0 = fam_C(15, 4, .7, 1)
    print(f"rank {lo}-{hi}: best on fit k={b[1]} N={b[2]} a={b[3]} fit {b[0]:.2f} vs general {mae(f0, FIT, lo, hi)[0]:.2f} | held-out: own {mae(fb, TEST, lo, hi)[0]:.3f} general {mae(f0, TEST, lo, hi)[0]:.3f} current {mae(current, TEST, lo, hi)[0]:.3f}", flush=True)
