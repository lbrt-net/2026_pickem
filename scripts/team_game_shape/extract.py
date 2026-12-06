"""Every regular-season team-game since 2014-15, from the local play-by-play: the seven stats the TEAM score uses.
pts, pts_allowed, paint_pts_allowed, fb_pts_allowed (points within FB_SEC of a live-ball start: defensive rebound or
steal), tov_forced, shot_clock_forced, dreb_margin. Output: teamgames.parquet (one row per team-game)."""
import os, sys, glob, re
from multiprocessing import Pool
import pandas as pd

PBP = os.path.expanduser("~/PycharmProjects/nba_api_tests/data/playbyplayv3")
OUT = os.environ.get("TEAM_SHAPE_DATA", os.path.dirname(os.path.abspath(__file__)))
FB_SEC = float(os.environ.get("FB_SEC", 8))


def clock_s(c):
    m = re.match(r"PT(\d+)M([\d.]+)S", c or "")
    return int(m.group(1)) * 60 + float(m.group(2)) if m else None


def game(path):
    d = pd.read_parquet(path)
    if d.empty:
        return []
    teams = [t for t in d.teamTricode.dropna().unique() if t]
    if len(teams) != 2:
        return []
    st = {t: dict(pts=0, paint=0, fb=0, tov=0, scv=0, dreb=0) for t in teams}
    other = {teams[0]: teams[1], teams[1]: teams[0]}
    last_miss_team = None
    start = {}  # team -> (period, clock seconds, kind) of its current possession start
    ids = {int(i): c for i, c in zip(d.teamId, d.teamTricode) if c and i}
    for r in d.itertuples(index=False):
        t, a, sub = r.teamTricode, r.actionType, r.subType or ""
        if a == "Turnover" and not t and r.personId and int(r.personId) in ids:
            t = ids[int(r.personId)]  # team turnover (shot clock, 8 seconds…): personId is the team id
        sec = clock_s(r.clock)
        if a == "Missed Shot" and t:
            last_miss_team = t
        elif a == "Free Throw" and t and "MISS" in (r.description or "").upper():
            last_miss_team = t
        elif a == "Rebound" and t:
            if last_miss_team and t != last_miss_team:
                if r.personId:
                    st[t]["dreb"] += 1
                start[t] = (r.period, sec, "live")
            last_miss_team = None
        elif a == "Turnover" and t:
            st[t]["tov"] += 1
            if "Shot Clock" in sub:
                st[t]["scv"] += 1
            o = other[t]
            live = sub in ("Bad Pass", "Lost Ball") or "steal" in (r.description or "").lower()
            start[o] = (r.period, sec, "live" if live else "dead")
        elif a == "Made Shot" and t:
            v = int(r.shotValue or 2)
            st[t]["pts"] += v
            x, y = r.xLegacy, r.yLegacy
            if v == 2 and x is not None and y is not None and abs(float(x)) <= 80 and float(y) <= 137.5:
                st[t]["paint"] += v
            s0 = start.get(t)
            if s0 and s0[2] == "live" and s0[0] == r.period and s0[1] is not None and sec is not None and s0[1] - sec <= FB_SEC:
                st[t]["fb"] += v
            start[other[t]] = (r.period, sec, "dead")
        elif a == "Free Throw" and t and "MISS" not in (r.description or "").upper():
            st[t]["pts"] += 1
    gid = os.path.basename(path)[:10]
    out = []
    for t in teams:
        o = other[t]
        out.append(dict(game_id=gid, team=t, pts=st[t]["pts"], pts_allowed=st[o]["pts"], paint_pts_allowed=st[o]["paint"],
                        fb_pts_allowed=st[o]["fb"], tov_forced=st[o]["tov"], shot_clock_forced=st[o]["scv"],
                        dreb_margin=st[t]["dreb"] - st[o]["dreb"]))
    return out


def season(dirname):
    files = sorted(glob.glob(os.path.join(PBP, dirname, "002*.parquet")))
    rows = []
    for i, f in enumerate(files):
        try:
            rows += game(f)
        except Exception as e:
            print("skip", f, e, flush=True)
    s = dirname[:7].replace("_", "-")
    for r in rows:
        r["season"] = s
    print(dirname, len(files), "games", flush=True)
    return rows


if __name__ == "__main__":
    dirs = sorted(d for d in os.listdir(PBP) if d.endswith("_regular_season") and "2017" <= d < "2026")
    with Pool(6) as p:
        allrows = sum(p.map(season, dirs), [])
    pd.DataFrame(allrows).to_parquet(os.path.join(OUT, "teamgames.parquet"))
    print("done", len(allrows), flush=True)
