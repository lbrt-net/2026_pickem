"""The shape of one NBA team-game for the TEAM projection, from every regular-season team-game 2017-18 → 2025-26:
how far each of the 7 TEAM stats lands from the team's own season average (per-stat quantiles on a normal-score grid)
and how the 7 move together (correlation of normal scores). Fast-break points: official 2021-26 only (no team-level
fast-break numbers before); the rest from the play-by-play (= official). Shot clock violations: a Poisson count around
the team's own rate (variance = mean in the data), so they get no deviation table."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import norm, poisson
HERE = Path(__import__("os").environ.get("TEAM_SHAPE_DATA", Path(__file__).parent))  # games_raw.parquet: build.py
OUT = Path(__file__).resolve().parents[2] / "backend/fantasy_2026_27/team_game_shape.json"
STATS = ["pts", "pts_allowed", "fb_pts_allowed", "paint_pts_allowed", "tov_forced", "shot_clock_forced", "dreb_margin"]
Z = np.round(np.arange(-4.5, 4.5001, 0.05), 2)
d = pd.read_parquet(HERE / "games_raw.parquet")
d["fb_pts_allowed"] = d.OPP_PTS_FB  # official 2021-26; NaN before
d["tov_forced"] = d.tov_forced  # play-by-play incl. team turnovers = official (100% on 2021-26)
key = ["season", "team"]
dev, zs, table = {}, pd.DataFrame(index=d.index), {}
rng = np.random.default_rng(0)
for s in STATS:
    ok = d[s].notna()
    mu = d[ok].groupby(key)[s].transform("mean")
    if s == "shot_clock_forced":
        lo, hi = poisson.cdf(d.loc[ok, s] - 1, mu), poisson.cdf(d.loc[ok, s], mu)
        zs.loc[ok, s] = norm.ppf(lo + rng.random(ok.sum()) * (hi - lo))
        continue
    e = d.loc[ok, s] - mu
    dev[s] = e
    zs.loc[ok, s] = norm.ppf((e.rank(method="average") - 0.5) / len(e))
    table[s] = np.quantile(e, norm.cdf(Z)).round(3).tolist()
R = zs[STATS].astype(float).corr(min_periods=1000).to_numpy()  # pairwise: fast-break pairs on 2021-26
w, v = np.linalg.eigh(R)
if w.min() <= 0:
    R = v @ np.diag(np.clip(w, 1e-6, None)) @ v.T; R = R / np.sqrt(np.outer(np.diag(R), np.diag(R)))
sd = {s: float(dev[s].std()) for s in dev}
out = {"about": __doc__.strip().split("\n")[0][:200], "seasons": sorted(d.season.unique().tolist()),
       "team_games": int(len(d)), "fast_break_team_games": int(d.fb_pts_allowed.notna().sum()),
       "stats": STATS, "z": Z.tolist(), "deviation_at_z": table, "deviation_sd": {k: round(x, 3) for k, x in sd.items()},
       "corr": np.round(R, 4).tolist(),
       "league_mean": {s: round(float(d.loc[d.season == "2025-26", s].mean()), 3) for s in STATS}}
json.dump(out, open(OUT, "w"))
pd.set_option("display.width", 200)
print(pd.DataFrame(R, index=STATS, columns=STATS).round(2))
print("deviation sd", {k: round(x, 2) for k, x in sd.items()})
