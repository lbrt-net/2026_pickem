# Univariate views: current vs new formula, sliced by tier / position / position x tier / minutes / archetype.
exec(open("/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/grid.py").read().split("out = []")[0])
import psycopg2, psycopg2.extras, numpy as np, pandas as pd

class KMeans:
    def __init__(self, n_clusters, n_init=20, random_state=0): self.k, self.n, self.rs = n_clusters, n_init, random_state
    def fit(self, X):
        X = np.asarray(X, float); rng = np.random.default_rng(self.rs); best = None
        for _ in range(self.n):
            C = X[rng.choice(len(X), self.k, replace=False)]
            for _ in range(100):
                L = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1)
                C2 = np.array([X[L == j].mean(0) if (L == j).any() else C[j] for j in range(self.k)])
                if np.allclose(C, C2): break
                C = C2
            inert = ((X - C[L]) ** 2).sum()
            if best is None or inert < best[0]: best = (inert, C, L)
        self.cluster_centers_, self.labels_ = best[1], best[2]; return self
c = psycopg2.connect(host="127.0.0.1", port=5499, user="postgres", dbname="prodcopy"); cur = c.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
cur.execute("SELECT id, position FROM fantasy_players"); POS = {r["id"]: r["position"] for r in cur.fetchall() if r["position"]}
rp = pd.read_csv("/Users/allan/PycharmProjects/nba-pipeline/data/raw/role_positions_single_2025_26.csv")
for pid, p in zip(rp.player_id.astype(str), rp.final): POS.setdefault(pid, p)
# archetypes: per-36 profile of each player-season (300+ minutes)
cur.execute("""SELECT pg.season, player_id pid, sum(minutes) m, sum(pts) pts, sum(oreb+dreb) reb, sum(ast) ast, sum(stl) stl, sum(blk) blk,
               sum(fg3m) fg3m, sum(fta) fta, sum(tov) tov FROM nba_player_games pg JOIN nba_games g USING (game_id)
               WHERE g.game_type='regular' AND pg.season IN ('2023-24','2024-25','2025-26','2026-27') AND minutes > 0 GROUP BY 1, 2""")
pf = pd.DataFrame(cur.fetchall()); pf["m"] = pf.m.astype(float)
F = ["pts", "reb", "ast", "stl", "blk", "fg3m", "fta", "tov"]
for f in F: pf[f] = pf[f].astype(float) * 36 / pf.m
big = pf[pf.m >= 300].copy()
Z = (big[F] - big[F].mean()) / big[F].std()
km = KMeans(n_clusters=7, n_init=20, random_state=0).fit(Z)
big["arch"] = km.labels_
cent = pd.DataFrame(km.cluster_centers_, columns=F)
print("archetype centroids (z, per 36):"); print(cent.round(2).to_string())
print(big.groupby("arch").size().to_string())
ARCH = {(s, p): a for s, p, a in zip(big.season, big.pid.astype(str), big.arch)}
# minutes as of each week (season to date)
gm = g.groupby(["season", "pid", "week"])["min"].agg(["sum", "size"]).reset_index()
MIN = {}
for (s, pid), x in gm.groupby(["season", "pid"]):
    x = x.set_index("week"); cs = 0; cn = 0
    for w in range(1, W + 2):
        MIN[(s, pid, w)] = cs / cn if cn else None
        if w in x.index: cs += x.loc[w, "sum"]; cn += x.loc[w, "size"]
F_CUR, F_NEW = current, fam_C(15, 4, .7, 1)
recs = []
for s in SEAS:
    rank = pr[(pr.season == s) & pr.pre.notna()].sort_values("pre", ascending=False).reset_index(drop=True)
    rk = {p: i + 1 for i, p in enumerate(rank.pid)}
    for r in R[s]:
        k = KN.get(min(r["n"], 5), 1.16) * r["cv"]
        lc, ln = F_CUR(r), F_NEW(r)
        i = rk[r["pid"]]
        mp = MIN.get((s, r["pid"], r["w"]))
        recs.append(dict(season=s, test=s in ("2025-26", "2026-27"),
                         tier="1-25" if i <= 25 else "26-100" if i <= 100 else "101-150" if i <= 150 else "151+",
                         pos=POS.get(r["pid"], "?"), mins=("?" if mp is None else "32+" if mp >= 32 else "24-32" if mp >= 24 else "<24"),
                         arch=ARCH.get((s, r["pid"]), -1),
                         ec=r["best"] - lc * (1 + k), en=r["best"] - ln * (1 + k)))
df = pd.DataFrame(recs); df.to_pickle(D + "views.pkl")
