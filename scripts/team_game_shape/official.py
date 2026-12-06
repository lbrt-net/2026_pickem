"""Official fast-break / paint points and turnovers per team-game, 2017-18 → 2025-26, from our pulled per-day player
stats (leaguedashplayerstats Misc + Base, whole game = period_0) summed by team; opponent from the schedule."""
import glob, os, pandas as pd
A = os.path.expanduser("~/PycharmProjects/nba_api_tests/data")
rows = []
for s in ["2017_18","2018_19","2019_20","2020_21","2021_22","2022_23","2023_24","2024_25","2025_26"]:
    sd = s.replace("_", "-")
    sch = pd.read_parquet(f"{A}/schedule/season_{s}.parquet")
    sch = sch[sch.game_id.astype(str).str.startswith("002")]
    for day in sorted(glob.glob(f"{A}/leaguedashplayerstats/{sd}/Regular_Season/*/period_0")):
        date = day.split("/")[-2]
        try:
            m = pd.read_parquet(f"{day}/Misc.parquet"); b = pd.read_parquet(f"{day}/Base.parquet")
        except Exception:
            continue
        t = m.groupby("TEAM_ABBREVIATION")[["PTS_FB", "PTS_PAINT"]].sum().join(b.groupby("TEAM_ABBREVIATION")[["TOV"]].sum())
        g = sch[pd.to_datetime(sch.game_date).dt.strftime("%Y-%m-%d") == date]
        for r in g.itertuples():
            for me, op in ((r.home_tricode, r.away_tricode), (r.away_tricode, r.home_tricode)):
                if me in t.index and op in t.index:
                    rows.append(dict(game_id=str(r.game_id), team=me, game_date=date, season=sd,
                                     fb_off=t.loc[op, "PTS_FB"], paint_off=t.loc[op, "PTS_PAINT"], tov_off=t.loc[op, "TOV"]))
    print(sd, len(rows), flush=True)
pd.DataFrame(rows).to_parquet(os.path.join(os.environ.get("TEAM_SHAPE_DATA", os.path.dirname(os.path.abspath(__file__))), "official.parquet"))
