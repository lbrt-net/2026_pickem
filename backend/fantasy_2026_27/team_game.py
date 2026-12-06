"""One NBA team-game for the TEAM projection (commissioner, 2026-12-05): the 7 stats the TEAM rules score — points
scored and allowed, fast-break and paint points allowed, turnovers and shot clock violations forced, the defensive
rebound margin — drawn together and scored by the league's own rules. The thresholds (under 100 = +30, under-125
steps, the bonuses) make the lopsided shape; nothing about the fantasy score itself is assumed, and no game totals
are resampled.

The shape comes from every regular-season team-game 2017-18 → 2025-26 (team_game_shape.json, built by
scripts/team_game_shape/fit.py): how far each stat lands from the team's own season average (a table over normal
scores, so the real skew and tails are kept) and how the 7 move together (their correlation — a game held under 100
is a game with few paint points and a won defensive glass). Shot clock violations are a Poisson count at the team's
own rate (variance = mean in the data). Counts are whole numbers and never below 0."""
import json
import math
from pathlib import Path

import numpy as np

SHAPE = json.loads(Path(__file__).with_name("team_game_shape.json").read_text())
STATS = tuple(SHAPE["stats"])
POISSON = "shot_clock_forced"
SIGNED = {"dreb_margin"}  # the only stat that can be negative
STEP = {"paint_pts_allowed": 2}  # paint points come in 2s (every real one is even): rounded to the step, so "40 or
                                 # fewer" is cut halfway to 42, as the real games are
_Z = np.array(SHAPE["z"])
_DEV = {k: np.array(v) for k, v in SHAPE["deviation_at_z"].items()}
DEV_SD = SHAPE["deviation_sd"]
LEAGUE_MEAN = SHAPE["league_mean"]  # the last finished season's averages: a stat with no team data falls back here
_CHOL = np.linalg.cholesky(np.array(SHAPE["corr"]))
_ERF = np.frompyfunc(math.erf, 1, 1)


def normal_scores(n: int, seed: int = 0) -> np.ndarray:
    """n rows of the 7 stats' joint normal scores (the league's correlation)."""
    return np.random.default_rng(seed).standard_normal((n, len(STATS))) @ _CHOL.T


def _poisson_at(u: np.ndarray, lam: float) -> np.ndarray:
    """The Poisson(lam) count at each cumulative probability u (smallest k with P(X ≤ k) ≥ u)."""
    k = np.arange(int(lam + 12 * math.sqrt(lam) + 12))
    logp = k * math.log(lam) - lam - np.array([math.lgamma(x + 1) for x in k])
    return np.searchsorted(np.cumsum(np.exp(logp)), np.minimum(u, 1 - 1e-12)).astype(float)


def draw(mean: dict, z: np.ndarray, scale: dict | None = None, share: float = 1.0) -> dict:
    """Stat lines for normal scores z (rows × 7): each stat = the team's average + how far that stat lands from its
    average at that score (the 2017-26 table) × scale (the in-season spread lever, 1 = the league's). share < 1: only
    that share of a game (the rest of a game in progress) — averages × share, swings × √share."""
    out = {}
    for i, k in enumerate(STATS):
        m = float(mean.get(k, LEAGUE_MEAN[k])) * share
        if k == POISSON:
            out[k] = _poisson_at(0.5 * (1 + _ERF(z[:, i] / math.sqrt(2)).astype(float)), max(m, 1e-9))
            continue
        st = STEP.get(k, 1)
        x = st * np.round((m + np.interp(z[:, i], _Z, _DEV[k]) * (scale or {}).get(k, 1.0) * math.sqrt(share)) / st)
        out[k] = x if k in SIGNED else np.maximum(x, 0.0)
    out["margin"] = out["pts"] - out["pts_allowed"]
    return out


def score(side: dict, lines: dict) -> np.ndarray:
    """scoring.points for many stat lines at once (same component math; a stat not in the lines scores 0)."""
    n = len(next(iter(lines.values())))
    tot = np.zeros(n)
    for c in side["components"]:
        if c["stat"] not in lines:
            continue
        v = lines[c["stat"]]
        if c["type"] == "per_stat":
            tot += c["points"] * v
        elif c["type"] == "steps":
            v = np.maximum(v, c.get("floor", -np.inf))
            tot += c["points"] * (np.maximum(0.0, c["below"] - v) // c["step"])
        else:
            hit = v < c["below"] if "below" in c else v >= c["at_least"]
            tot += np.where(hit, c["points"], 0.0)
    return tot


def add(a: dict, b: dict) -> dict:
    """Two stat lines (or arrays of them) added stat by stat — a game so far + the rest of it."""
    out = {k: a.get(k, 0.0) + b[k] for k in STATS}
    out["margin"] = out["pts"] - out["pts_allowed"]
    return out


def week(totals: np.ndarray, games: int, floor: float | None, mode: str, tonight: np.ndarray | None = None,
         done: float = 0.0, q_n: int = 100, seed: int = 1) -> tuple[float, float, list]:
    """(mean, variance, q_n quantiles) of a team's week: `games` more games drawn from its game totals, plus tonight
    (a game in progress: its own final-score draws) when given. best_game: the best of them, never below floor (its
    best finished game); sum: done (finished games' points) + all of them."""
    rng = np.random.default_rng(seed)
    n = len(totals)
    cols = [totals[rng.integers(0, n, n)] for _ in range(games)] + ([tonight] if tonight is not None else [])
    if mode == "best_game":
        w = np.max(np.vstack(cols), axis=0) if cols else np.zeros(n)
        if floor is not None:
            w = np.maximum(w, floor) if cols else np.full(n, floor)
    else:
        w = done + (np.sum(np.vstack(cols), axis=0) if cols else np.zeros(n))
    s = np.sort(w)
    q = [round(float(s[min(n - 1, int((j + 0.5) / q_n * n))]), 2) for j in range(q_n)]
    return float(w.mean()), float(w.var()), q


def centre(mean: dict, side: dict, target: float, scale: dict | None = None, z: np.ndarray | None = None) -> dict:
    """The same team with its points allowed moved so its average game scores `target` (the preseason PROJ AVG from
    the roster's defense: points allowed is the stat a defense moves). Same draws throughout, so the search is exact."""
    z = normal_scores(20000, seed=0) if z is None else z
    f = lambda d: float(score(side, draw({**mean, "pts_allowed": mean["pts_allowed"] + d}, z, scale)).mean())  # noqa: E731
    lo, hi = -40.0, 40.0  # allowing fewer points never scores less
    if not f(lo) >= target >= f(hi):
        return mean
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > target else (lo, mid)
    return {**mean, "pts_allowed": mean["pts_allowed"] + (lo + hi) / 2}


def curve(totals: np.ndarray, mode: str, n_max: int = 10, seed: int = 3) -> dict:
    """A team's weekly curve from its game totals: expected / 25th / 90th percentile of the best (or sum) of
    1..n_max games — what week_projection reads for PROJ MAX and MAX low / high."""
    rng = np.random.default_rng(seed)
    n = len(totals)
    out = {"e": [], "p25": [], "p90": []}
    for k in range(1, n_max + 1):
        g = totals[rng.integers(0, n, (n, k))]
        w = g.max(axis=1) if mode == "best_game" else g.sum(axis=1)
        out["e"].append(round(float(w.mean()), 2))
        out["p25"].append(round(float(np.percentile(w, 25)), 2))
        out["p90"].append(round(float(np.percentile(w, 90)), 2))
    out["avg"] = round(float(totals.mean()), 2)
    return out
