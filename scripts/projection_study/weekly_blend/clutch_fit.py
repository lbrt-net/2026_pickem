import numpy as np, pandas as pd, itertools
D = "/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/"
df = pd.read_pickle(D + "clutch_rows.pkl")
FIT = df.season.isin(["2023-24", "2024-25"]); TEST = df.season.isin(["2025-26", "2026-27"])
for c_ in [c for c in df if c.startswith("h_") and c != "h_n"]:
    df[c_ + "_has"] = df[c_].notna().astype(float); df[c_] = df[c_].fillna(df.loc[FIT, c_].mean())
df["h_has"] = (df.h_n > 0).astype(float)
X0 = ["s_cl", "s_pts", "s_fga", "s_fta", "s_m", "s_fg3m", "s_ast", "s_tov", "h_cl", "h_pts", "h_m", "h_fta"]
def fit(cols, tr):
    A = np.column_stack([np.ones(tr.sum())] + [df.loc[tr, c] for c in cols]); wv = np.sqrt(df.loc[tr, "n_fut"].to_numpy())
    b = np.linalg.lstsq(A * wv[:, None], df.loc[tr, "y"].to_numpy() * wv, rcond=None)[0]; return b
def pred(cols, b, m): return b[0] + sum(b[i + 1] * df.loc[m, c] for i, c in enumerate(cols))
def ev(p, m, y="y"):
    yy = df.loc[m, y]; ok = yy.notna(); e = (yy - p)[ok]; wv = df.loc[m, "n_fut"][ok]
    return 2 * np.average(e.abs(), weights=wv), np.corrcoef(p[ok], yy[ok])[0, 1] if p[ok].std() > 0 else 0
print("clutch FANTASY points per game (2 per clutch point); miss = rest-of-season average; held-out '26+'27")
lg = np.average(df.loc[FIT, "y"], weights=df.loc[FIT, "n_fut"])
print(f"league average for everyone: miss {ev(pd.Series(lg, index=df.index[TEST]), TEST)[0]:.3f}")
print(f"his 3 seasons before (what the site uses now): miss {ev(df.loc[TEST, 'h_cl'], TEST)[0]:.3f} corr {ev(df.loc[TEST, 'h_cl'], TEST)[1]:.2f}")
print(f"his season so far: miss {ev(df.loc[TEST, 's_cl'], TEST)[0]:.3f} corr {ev(df.loc[TEST, 's_cl'], TEST)[1]:.2f}")
print(f"league clutch share x his points this season: miss {ev(0.0357 * df.loc[TEST, 's_pts'], TEST)[0]:.3f} corr {ev(0.0357 * df.loc[TEST, 's_pts'], TEST)[1]:.2f}")
print("\nsingle stats (fit a + b*x on '24+'25):")
for c_ in X0:
    b = fit([c_], FIT); m, r = ev(pred([c_], b, TEST), TEST); print(f"  {c_:7s} miss {m:.3f} corr {r:.2f}")
print("\nbest small combos:")
res = []
for k in (2, 3, 4):
    for cols in itertools.combinations(X0, k):
        b = fit(list(cols), FIT); res.append((ev(pred(list(cols), b, FIT), FIT)[0], cols))
res.sort()
for m_fit, cols in res[:5]:
    b = fit(list(cols), FIT); m, r = ev(pred(list(cols), b, TEST), TEST); m4 = ev(pred(list(cols), b, TEST), TEST, "y4")[0]
    print(f"  {cols} fit {m_fit:.3f} held-out {m:.3f} corr {r:.2f} next-4-wks {m4:.3f} coefs {np.round(b, 4).tolist()}")
b = fit(X0, FIT); m, r = ev(pred(X0, b, TEST), TEST); print(f"  all {len(X0)} stats: held-out {m:.3f} corr {r:.2f}")
