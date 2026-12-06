"""Every regular-season team-game 2017-18 → 2025-26 with the 7 TEAM stats, best source per stat → games.parquet."""
import json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__import__("os").environ.get("TEAM_SHAPE_DATA", Path(__file__).parent))
RAW = Path.home() / "PycharmProjects/nba-pipeline/data/raw"
def rows(p):
    j = json.load(open(p)); rs = j["resultSets"][0] if isinstance(j["resultSets"], list) else j["resultSets"]
    return pd.DataFrame(rs["rowSet"], columns=rs["headers"])
d = pd.read_parquet(HERE / "teamgames.parquet"); d = d[d.season >= "2017-18"].copy()
logs = []
for s in ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]:
    m = rows(RAW / "team_logs_misc" / f"{s}.json")[["GAME_ID", "TEAM_ABBREVIATION", "OPP_PTS_FB", "OPP_PTS_PAINT"]]
    o = rows(RAW / "team_logs_opponent" / f"{s}.json")[["GAME_ID", "TEAM_ABBREVIATION", "OPP_TOV", "OPP_PTS"]]
    logs.append(m.merge(o, on=["GAME_ID", "TEAM_ABBREVIATION"]))
logs = pd.concat(logs).rename(columns={"GAME_ID": "game_id", "TEAM_ABBREVIATION": "team"})
d = d.merge(logs, on=["game_id", "team"], how="left")
ofc = pd.read_parquet(HERE / "official.parquet"); ofc["game_id"] = ofc.game_id.str.zfill(10)
d = d.merge(ofc[["game_id", "team", "fb_off", "tov_off"]], on=["game_id", "team"], how="left")
h = d.OPP_TOV.notna()
print("rows", len(d), "with team logs", h.sum())
print("check pts_allowed exact", (d.loc[h, "pts_allowed"] == d.loc[h, "OPP_PTS"]).mean(), " paint exact", (d.loc[h, "paint_pts_allowed"] == d.loc[h, "OPP_PTS_PAINT"]).mean())
for c in ("tov_forced", "tov_off"):
    x = d.loc[h, c]; y = d.loc[h, "OPP_TOV"]
    print(c, "exact", (x == y).mean().round(3), "corr", x.corr(y).round(3), "mean gap", (y - x).mean().round(2),
          "TOV15 agree", ((x >= 15) == (y >= 15)).mean().round(3), "after +gap", ((np.round(x + (y - x).mean()) >= 15) == (y >= 15)).mean().round(3))
x = d.loc[h, "fb_off"]; y = d.loc[h, "OPP_PTS_FB"]
print("fb player sums exact", (x == y).mean().round(3), "corr", x.corr(y).round(3), "FB<=12 agree", ((x < 13) == (y < 13)).mean().round(3))
d.to_parquet(HERE / "games_raw.parquet")
