Builds `backend/fantasy_2026_27/team_game_shape.json`, the shape of one NBA team-game for the TEAM projection
(DECISIONS 2026-12-05). Set `TEAM_SHAPE_DATA` to a scratch folder for the intermediate files, then run in order:

1. `extract.py` — every regular-season team-game 2017-18 → 2025-26 from the local play-by-play (nba_api_tests):
   points scored / allowed, paint points allowed, turnovers and shot clock violations forced (team turnovers
   included), defensive rebound margin → teamgames.parquet. Matches official: points and paint 99%+, turnovers 100%.
2. `official.py` — per-day player sums (fast-break / paint / turnovers) → official.parquet (only used to fill
   fast-break points for 2017-21 in checks; not in the fit).
3. `build.py` — joins the official team logs (nba-pipeline, 2021-26: fast-break points) → games_raw.parquet.
4. `fit.py` — each stat's swing around its team-season average (table over normal scores) + the 7 stats'
   correlation (fast-break pairs on 2021-26) + last season's league averages → team_game_shape.json.
