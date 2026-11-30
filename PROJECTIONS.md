# Projection model — rules, decisions, known failures

The fantasy projection system: **per-game** projections for every player (what he does in a game he plays).
Availability (games played), weekly max, win probability and draft value come later and build on this.

Conventions:
- Seasons are named by their **ending year**: '25 = 2024-25, '27 = 2026-27 (the season we project for the draft).
- **'26 (2025-26) is the validation season** when testing: never fit on it, never use it to pick test players.
  When projecting '27 for real, '26 is an ordinary input.
- Per-game FP uses the league scoring in `backend/fantasy_2026_27/logic.py` **minus BLKD** (BLKA game logs are pulled,
  not wired in yet).
- Check list after any change: `nba-pipeline/data/raw/top50_superset_23_26.csv` (87 players who were top 50 in FP/G in
  any of '23–'26), especially the ones injured in '26.

Study scripts live in `scripts/projection_study/` (copied from the session; they hard-code local paths). Output files
are in `nba-pipeline/data/raw/`. Numbers below are from runs on 2026-10-06.

## The chain

```
poss/G      = MPG × pace / 48
FGA/G       = poss/G × FGA per 75 / 75          (FTA, AST, STL, BLK, TOV, OREB, DREB the same way)
FG points   = FGA/G × Σ_zone (zone share × zone FG% × 2 or 3)
points      = FG points + FTA/G × FT%
FP/G        = league scoring over the projected line
```

## Rules

### Which seasons feed a projection
- Rates: the **3 seasons before the target**, weighted by possessions (a season with 0 games drops out on its own).
  Zone mix: 5 seasons.
- **Base season** (minutes, usage, career features) = most recent input season with **30+ GP**; else 20+; else any.
  (2026-10-07: was 50+. Chosen on the '24/'25 targets: 50 → 457 within 3 FP/G, 40 → 464, 30 → 464, 20 → 466. A 30-game
  season is a real look at how he plays now: Wembanyama '26 28.4 → 33.6 (actual 33.1), Zion 27.1 → 22.2 (22.4).
  Embiid still too high: base '24, 32.1 vs 28.0.)
  Injury-shortened seasons don't set the base. Age = base-season age + the seasons in between.
- **Missing time to injury does not lower the per-game projection** (age still applies). Injury effects belong in the
  availability model. Known cost: a young player's real breakout in a short season gets under-weighted (Brandon Miller
  '25), and an old player's real decline in a short season too (Paul George '25). Open idea: GP-weighted blend of
  recent seasons instead of one base season.

### Late-season jumps (tank runway)
Principle (commissioner): teams that are trying to win don't give bad players minutes; late-season minutes on a team
that has stopped trying aren't real, and the fantasy season ends before the NBA's anyway.
- Use the **whole season** by default (for good players it doesn't matter).
- A player-season is a **late jump** if, in the **final fifth** of the schedule, he played **15+ minutes per team game**
  after **nothing** in the first 80%: under 10 MPG in games played (5+ games), or under 5 games and he wasn't an
  established player the year before (prior-season MPG under 20). Injury returns (Tatum, Herro, Kyrie) are excluded
  by that second test.
- For those player-seasons the **final fifth counts at 1/10 weight** (games, minutes, possessions, box totals), so the
  projection follows his first-80% role.
- '26 validation: neutral overall (FP/G error 3.09 both ways). Helped McLaughlin, Juzang, AJ Johnson; hurt
  Mamukelashvili and Gillespie (their late runway was real). Drew Timme ('25: 0 → 15.9 in the final fifth) no longer
  gets a veteran projection at all.

### Minutes (MPG)
- Base MPG = base-season MPG, pulled toward bench minutes (16) when he has **under 60 games over the 3 input seasons**
  (share kept = games / 60), **downward only** (2026-10-06 fix: the pull used to lift deep-bench players toward 16;
  McCullar 7 → 19.6 projected, actual 7.4. Now a short history can lose minutes, never gain them; '26 bias +0.86 → +0.46).
  Stars are untouched.
- **Young minutes** (2026-10-07): under 24 in the projected season → **+1.5 MPG**. Under-24s beat their projection
  every season (FP/G +1.6 '24, +1.6 '25, +1.5 '26 holdout; minutes +1.1 / +2.2 / +0.6). After: +1.0 / +0.8 / +0.7;
  all-player within 3 FP/G 223 → 225 ('24), 241 → 246 ('25), 229 → 232 ('26).
- Plus a **career model** for next-season change, additive bands, trained only on **healthy** transitions
  (50+ GP in the prior, base and next season) that end before the target season:
  age band, years in the league, production tier (usage × MPG, fifths), prior-year minutes trend,
  **team quality** (point differential of the team he earned the minutes on), **moved** (on a different team in the
  target season, from the roster), and **bad team + low impact** (team ≤ −4/G and PIE below median).
- Evidence for the team-quality terms ('22→'26, 15+ MPG): minutes earned on a tank team (≤ −8/G) drop 2.5 the next
  year (4.4 if he moves); on a +4 team they rise 0.2. Bad team + low PIE: −3.3.

### Bad players: EPM flag ('27 only, temporary)
- Players with **'26 EPM ≤ −2.5** (hand-entered list) lose **2.5 FP/G**, applied as a minutes cut (every counting stat
  scales). Evidence: in '26 those players came in 2.6 FP/G under their projections; everyone else +0.5. Roughly flat
  across EPM bands, so it's a flag, not a slope. **Uncalibrated** (needs '25 EPM to size it properly).
- PIE (box-score impact) and on-court net rating did **not** identify these players (Capela, Cam Thomas looked good by
  PIE; Olynyk top on net rating) — tested and dropped.

### Pace, possessions
- Pace = the player's own on-court PACE ('24–'26 style 3-season window, minutes-weighted, recency ×3/season).
  Treated as a team stat in spirit; own on-court pace tested better than the team's (1.84 vs 2.14).
- Possessions from NBA `POSS`. (A box-score estimate matched it within ±1.5%.)

### Usage
- **Resplit** each target roster: every player's base-season usage and MPG, team scaled to 100% (Σ usage × MPG = 48),
  cap 40%, excess handed back proportionally.
- Base usage: re-split for **players who stayed**; **own usage for movers** (the re-split has no skill for them).
- Then an **age + usage level + moved** adjustment for everyone (2026-10-06, `usage2.py`): from 31 on players lose 1–2
  points beyond the roster arithmetic; high-usage players drift toward the middle, more after a move. Fit on '22→'25 for
  the '26 test (52 of 95 within 1.5 points vs 48), on all four season changes for '27. Anthony Davis '27: 30.1% → 25.9%.
- **Efficiency does not predict usage**: last season's TS% and eFG% vs zone-expected showed no pattern; left out.
- Usage scales FGA/75 and FTA/75 × (new/old)^0.5 and TOV/75 × (new/old), now for movers too.

### Shooting
- **Zone share**: 5 seasons, each weighted 5× the one before, no trend (trend didn't help).
- **Principle (commissioner, 2026-10-07): volume follows skill, for every shot.** Good at a shot → he takes it often;
  bad at it → he stops. Low volume + bad % is believed, never pulled up (Gobert: 0% from 3, 30.1% paint, 17.6% mid). A
  pull up must be earned by real volume. Low volume + good % is tempered (thin evidence). Real volume + good % is his own
  number — elite shooters are never pulled toward the league or a fixed number. Misses are fine if the method makes sense.
- **Players like him** (`rare_zone_by_ht.json`): zone FG% of players who rarely shoot from that zone (1–19 att in a
  season, '21–'25), by height band (≤6'2", 6'3–6'5, 6'6–6'8, 6'9–6'10, 6'11+). This, never the league, is the comparison:
  - small sample that looks good (under 100 attempts in the window, above that line) → tempered toward it, his own makes
    half weight at 20 attempts (all zones; rim uses the height + assisted line below);
  - small sample that looks bad → his own number;
  - zone never shot from in the window → that line minus 7.5 pts (same logic as FT).
- **Rim FG%**: his own 3-season rate. Height + assisted share of 2PM line = 65.7% at 6'6" / 60% assisted, +0.9 pt per
  inch, +0.69 pt per 10 pts assisted (explains 38% of the between-player gap at the rim); used only to temper a small
  sample that looks better than it.
- **Paint (non-RA) FG%**: his own 3-season rate (height + assisted explain only 5%: touch, not size). Below 38% pulled up
  toward 38% only as far as real volume earns it: none under 100 paint att a season, 65% of the gap at 250+.
- **Young players**: under 24 in the projected season → +1.5 pts at the rim, +2 in the paint (test '24+'25 and holdout '26
  both show under-24s beating their 3-season rate).
- **Mid-range FG%**: 5-season average (1 season carries over at 0.39, 3 at 0.52; 2–4 about equal), then a bracket:
  38–45% untouched; below 38% pulled up toward 38% only as far as volume earns it (none at ≤100 mid attempts over the 5
  seasons, 65% of the gap at 300+); above 45% pulled toward 45% only on thin evidence (halfway at ≤100, none at 300+).
- **FT%**: his own 3 seasons, no pull (3 ≥ 5 seasons: '26 120 vs 117 of 192 within 4 pts). No FT history in 3 seasons →
  FT% of rarely-fouled players (<30 FTA in a season, '21–'25) by height minus 7.5 pts: 69.9 / 68.3 / 65.8 / 62.5 / 59.4
  for ≤6'2", 6'3–6'5, 6'6–6'8, 6'9–6'10, 6'11+.
- **3P%**: on his combined 3s over 3 seasons — below 34% pulled up toward 34% only as far as volume earns it (none under
  50 att/season, 70% of the gap at 250+) × assisted share of his made 3s (half the pull at ≤60% assisted, full at 95%+);
  above 38% pulled toward 38% only on thin volume (halfway at 50 att/season, none at 250+); 34–38% untouched.
  Corner/above-break split kept. 3 seasons beat 2, 4, 5. Rejected: halfway-to-38% at any volume (Curry 40.9 → 39.4),
  league-average pull, credibility weighting toward the league (K ≈ 400), separate corner/above-break caps. 14 "proven"
  shooters for '27 (38%+ on 200+ 3PA each of 3 seasons) keep their number under the volume rule.
- **Assisted share** (LeagueDashPlayerStats Scoring, '21–'26, `player_scoring/`): share of 3PM assisted carries over at
  0.88. No effect on whether good shooters hold; bad shooters (<35%) on mostly-assisted 3s bounce back more (+3.9 test /
  +2.5 holdout at 95%+ assisted vs +1.8 / +0.9 under 85%) — applied in the 3P% rule above.
- '26 validation (100+ attempts in the zone, within 4 pts): rim 132/219 (last season 119), paint 83/145 (68), mid 29/60 (23).
- Low-volume corner specialists: only 5 cases (<150 3PA/season, 40%+ corner share, 38%+), two held, Wallace fell twice.
- Zones: restricted area, paint (non-RA), mid-range, corner 3 (L+R), other 3 (above the break + backcourt).

### Other counting stats (per 75)
| Stat | Recency weight per season | Notes |
|---|---|---|
| FGA, FTA | ×2 | usage-scaled for stayers |
| AST | ×5 | usage didn't help |
| STL | ×1 (pool 3 seasons) | noisy |
| BLK | ×5 | |
| TOV | ×2 | usage-scaled for stayers (full strength) |
| OREB | ×2 | individual — no team adjustment (tested) |
| DREB | ×2 | shared with teammates: −0.62 DREB% per +1 of teammates' minutes-weighted DREB% (prior-season team → target roster), **wired in 2026-10-06**; moved the right way 80 of 129 times in '26 |

### BLKD (own shot blocked) — wired in 2026-10-06 (FP/G now includes −0.5 × BLKD; '26 actuals use game-log BLKA)
- Source: BLKA from season game logs (PlayerGameLogs).
- League block rate per zone from a non-negative fit over '22–'25 player-seasons (200+ FGA):
  RA 10.4%, paint 6.2%, mid 0.3%, corner 3 3.7%, other 3 2.6% (5.4% of all FGA). Zones are collinear and blocks are
  only known as season totals, so the per-zone split isn't literal (mid looks too low); the totals predict well.
- Player factor = (his BLKA + 15) / (zone-expected BLKA + 15) over the input seasons (catch-and-shoot vets ~0.55,
  small drivers ~1.6).
- Projection = projected zone attempts × zone rate × factor. '26: error 0.087 BLKD/G, corr 0.91 (vs 0.112 / 0.87 for
  his own blocked-per-FGA). Typical 0.46/G; most 1.3/G (Zion, Jaylen Brown) → about −0.65 FP/G.

### Rookies
- Separate model, fit on the '22–'26 rookie classes (rookie-year per-game, 10+ GP):
  FP/G and MPG linear in **ln(draft pick)**, **height**, **weight**, and the **point differential (per game) of the
  team he joins, from the season before**. Undrafted = pick 61.
- Bad teams play rookies more: a −10 team vs a +10 team is +4.3 FP/G, +8.6 MPG.
- Misses at both ends (Flagg 16.9 → 24.4; Maluach 13.7 → 5.2). Picks 1–5 beat the projection by +6 on average
  ('26 class, n=5).
- Variants tested leave-one-class-out on '22–'25 (within 3 FP/G of 259): current 143; + top-3 bonus 141; + top-5 141;
  top-3 without height/weight 137; + 6'10"+ outside top 5 marked down 141; pick/team/top-3/tall 139. None kept: the
  '26 top-pick and tall-rookie misses aren't in the earlier classes (`rookie_cv.py`).

### Positions (one per player)
- Role-based, from '26 stats: **C** = top 20% by a size/rebounding score (height, REB% ×2, BLK/75 ×2);
  **G** = top 40% of the rest by a creation score (AST%, 3PA share, −height); **F** = everyone else.
- **Overrides** win: `nba-pipeline/data/raw/position_overrides.csv` (Giannis, Barnes, Mobley → F).
- Rookies / players without '26 stats: the roster's listed position (first letter).
- Box-score starting positions (most frequent start, '23–'26) were the old rule. Only 6 of the '26 top 60 move under the
  role rule (Bane, Amen Thompson, Brandon Miller, Daniels G → F; Avdija, Knueppel F → G), so balance barely changes.
  Starter − replacement ('26 weekly best game, top N per slot): 8 teams G 5.9 / **F 1.3** / C 5.3 / FLX 0.8 / TEAM 9.8;
  10 teams 5.3 / 1.9 / 5.9 / 1.0 / 11.8; 12 teams 5.6 / 2.1 / 5.5 / 0.8 / 11.4. (2026-10-07 correction: the earlier
  "F 3.5" came from a dual-eligibility version, not the final one-position rule.) F is flat because good players are
  mostly forwards. Balance goes through the league guides (commissioner's call).
- TEAM slot (weekly margin total) is worth more than any player slot at 8+ teams (9.8–11.8) — needs its own scaling.

### Uncertainty and dispersion
Moved to `DISPERSION.md` (running log of spread / PROJ MAX experiments and ideas).

## Validation ('23–'25 → '26, 393 players with 20+ GP)
FP/G error **3.09** (median ~2.6), within ±3: 57%, ±6: 88%, bias ≈ 0. Minutes error 4.05.
Biggest misses are all minutes/role changes (Rollins, Porter Jr., Alexander-Walker up; Mogbo, Sochan, Tyus Jones,
Cam Thomas down).

## Data on disk (nba-pipeline/data/raw/ unless noted)

| What | Seasons | Source |
|---|---|---|
| Traditional box scores | '21–'26 (prod: '22–'26) | boxscoretraditionalv3 per game (`nba-pipeline/data/box_scores/`, `raw/box_scores_traditional/`) |
| Season game logs incl. BLKA, PFD | '21–'26 | PlayerGameLogs (`game_logs/`) |
| Shot zones, league-wide | '21–'26 | LeagueDashPlayerShotLocations, By Zone (`shot_locations/`) |
| Player / team advanced (POSS, PACE, USG_PCT, PIE, REB%, AST%) | '21–'26 | LeagueDashPlayerStats / LeagueDashTeamStats, Advanced, Totals |
| Bios (age, height, weight, draft) | '20–'26 | LeagueDashPlayerBioStats (`bios/`) |
| Draft history (incl. 2026 class) | all | DraftHistory (`draft_history.json`) |
| Team rosters | 2025-26, 2026-27 | CommonTeamRoster (`rosters/`) |
| Schedules | '21–'26 | nba-pipeline (`schedules/`) |
| EPM ('26, partial, hand-entered) | '26 | screenshots → `epm_manual_2025_26.csv` (TODO replace) |
| Outputs | | `projections_2026_27.csv`, `rookie_projections_2026_27.csv`, `role_positions_single_2025_26.csv`, `validation_26_all.csv` |

Gotchas: advanced `MIN` is per game even with PerMode=Totals (season minutes = MIN × GP); `POSS` is a season total.

## Known failures / open items
- **Role changes** (minutes up or down with a new role) are the biggest error source. Roster competition (depth
  rank at his position on the target roster) is the next thing to try.
- **Usage for movers**: no skill; they regress to the middle (<17% usage gain +1.6, >21% lose −1.7). Not modeled.
- **Shot-mix development** (Adebayo, Turner to 3s faster than trend). Not modeled.
- **Team continuity weighting** didn't help shot share. Dropped.
- **Decline signal** (last year's minutes trend) is mostly injury noise; on healthy seasons only, a 4+ minute jump
  gives back ~2.6 the next year.
- **Young players beat projections (+1.6), old players miss (−1.1)** beyond the minutes aging — rate-side age
  adjustment proposed, not built.
- '27 board check: top-50-list players outside the projected top 80 are mostly old or moved (DeRozan, Vučević,
  Ayton, Holiday, Beal, Turner); Keyonte George (22) at 20.0 is probably low (young-player under-projection).
- **No projection** for ~60 undrafted rookies / two-ways and a few returners (Hezonja, Zhaire Smith…): they stay in
  the draft list with a **blank projection** (commissioner's call).
- **EPM flag** is uncalibrated and from a partial, hand-entered table.

## Planned (commissioner, 2026-10-07)
- **Clutch-time scoring for players** will be added back to the projection work (not for TEAM).

## Free-agent advisor backtest (2026-10-11)

`scripts/projection_study/fa_advisor.py`. Question: which blend best predicts NEXT week's score (best game) for the
players a team could pick up (outside the top 60 by season-to-date average that week)? Weeks Mon–Sun, '22–'26
(prior season available for each); params picked on '22–'25, '26 held out. Metric: actual next-week score of the
advisor's top 10 (best possible = the 10 who actually scored most).

| Method | '22–'25 | '26 holdout |
|---|---|---|
| Last week only | 26.0 | 25.3 |
| Season average only | 27.3 | 26.5 |
| Best: 4-week half-life, all recency, + last season worth 10 games | **27.6** | **27.3** |
| Best possible | 39.9 | 40.6 |

- Leaning on last week alone is the worst; a season average already gets most of the way.
- Recency (4-week half-life) plus a light pull toward last season adds ~0.5–0.8 a week.
- Next week's game count did NOT help (with each player's own spread or a steady 35% spread): best-game weeks
  reward a high level more than extra games. Schedule left out.
- The ceiling is far: ~1.5–1.9 of the advisor's top 10 are in the actual top 10. Week-to-week noise dominates.

## Free-agent study, commissioner's spec (2026-10-11)

`scripts/projection_study/fa_study.py`. 12 teams; the top 72 players and top 12 NBA teams by last season are drafted;
no transactions all season; everyone else is a free agent each week. Target = next week's score (best game).
Weeks 4–end of '22–'26 (players), '24–'26 (NBA teams).

**Best formula: season points per game × availability** (share of his team's games he played in the last 4 weeks).
Top-10 picks averaged 28.3 next week (best possible ~40); first or near-first in every season (25.5–29.6); won the
most weeks (24 of the ~95). A linear model over every part tied it on the '26 holdout (28.4), so the simple formula stays.

| Formula | all seasons |
|---|---|
| Season per game × availability | **28.3** |
| Points/min × last-2-week minutes × availability | 28.2 |
| 4 weeks + season + last season blend | 28.1 |
| Last 4 weeks | 27.7 |
| Last 2 weeks | 26.7 |
| Last week | 25.7 |
| Season average of weeks played | 25.4 |

- How much data: per-game quality is best measured over the whole season; recent weeks matter only for whether he is
  PLAYING (availability, minutes). Last week alone is the worst predictor of level.
- What matters: points per minute × recent minutes, availability, next week's game count (small), then form.
  Last season adds little once a few weeks are in.
- Predictable players: low-minute players miss least in points but are low-ceiling; 28+ minute players swing most
  (±8 a week). Players with ≤8 games are mostly noise.
- Benefit (frozen rosters, so injured starters stay in lineups — this flatters the advice): the #1 free agent
  outscored a team's weakest starter on 10.3 of 12 teams a week; the #1 free-agent NBA team outscored a team's own
  NBA team on 6.7 of 12.

### Do hot streaks last? (2026-10-11)

Players whose last 4 weeks were ≥6 pts/game above how they'd played before (1,470 cases, '22–'26):
| Streak type | Before | Streak | Next 4 weeks | Share kept |
|---|---|---|---|---|
| With +4 minutes a game (new role) | 8.7 | 17.0 | 14.0 | 63% |
| Same minutes | 18.5 | 25.9 | 21.9 | 47% |
Best guess for anyone: 50% last 4 weeks + 50% before (60/40 when minutes jumped). A streak-aware formula
(that blend × availability) vs season-only: next week 28.30 vs 28.15, next 4 weeks 27.58 vs 27.52 — a tie, the
streak-aware one slightly ahead and closer to how people think. Use the streak-aware one.

### Schedule, done properly (2026-10-11)

The earlier "schedule doesn't help" was a bad implementation (noisy own SD; availability applied twice). Proper week
projection = expected best game: games played ~ Binomial(team games next week, availability), best of k ≈ level +
SD·E[max of k], SD = own spread shrunk to 35% of level (12-game prior). Top-10 free-agent picks, next week:
level only 28.72 vs week projection 29.07; better in 4 of 5 seasons (tie in '25), won 51 of 85 weeks.
Two levels for the advisor: better player (level × availability → add/drop) and better this week (week projection).

## Missed-game streaks → 1+ Game % (2026-10-11)

Chance a player plays his team's next game after missing its last n in a row (box scores, played = MIN > 0, 10+
games with the team; scripts/projection_study/miss_streak.py). Fit '22–'25 / check '26:
0 → 87.9 / 87.5% · 1 → 48.1 / 53.0% · 2 → 35.9 / 38.9% · 3 → 31.2 / 29.2% · 4 → 27.1 / 25.7% · 5 → 23.0 / 20.2% ·
6+ → 15.4 / 14.8%. One miss halves the next game's chance; the curve flattens after that. Used live in Roster's
1+ Game % (lineup.MISS_STREAK), scaled by the player's own availability. ESPN's yellow dot isn't used — the
official-report history that could measure it is only pulled for Oct–Nov 2021.

## Scattered vs stretch missed games (2026-10-12)

Commissioner: two kinds of missing time. Scattered = sits 1–2 games here and there (rest, load management, nagging);
stretch = healthy he plays everything, then gone 3+ games in a row. Box scores '21–'26 (played = MIN > 0), within each
player's span with a team; recent seasons weighted more. scripts/projection_study/availability_patterns.py →
derived/availability_patterns.csv. Scattered = chance he sits a given game while otherwise healthy; stretch = share of
games lost to 3+ game absences.

Checks (scattered / stretch / long absences a season): Kawhi .109 / .123 / 1.4 (scattered, top-10 among the top 100);
LaMelo .056 / .209 / 1.8 (low scattered, high stretch); Embiid .151 / .294 / 2.3 (both, worst in the top 100 for
stretch, 2nd for scattered). Top-100 medians: scattered .055, stretch .113. Most scattered: Porziņģis .172, Embiid,
Mark Williams, Zion, Morant, PG, Kawhi, Jaylen Brown, Kyrie, Butler. Most stretch: Embiid, AD .250, Morant, Franz
Wagner .224 (scattered .018 — pure stretch), Herro, Anunoby, PG, Beal, LaMelo, Mark Williams.
Caveat: whole seasons missed (outside a player's span) aren't counted — Kawhi's late starts don't show here.
Next: weekly best uses only the scattered rate (per-game chance he plays when healthy); stretch feeds expected games
and the chance of a zero week. Not applied to the projections yet.
Rerun, same day: a player who spent the season with one team now counts his team's whole schedule (season-start and
season-end absences — Kawhi's late debut, Wemby's clots — were missed before). Kawhi .105 / .211 / 1.7 (now both);
Wemby .075 / .064 / 0.7 (by year: rookie '24 sat 10 single games = scattered; '25 the clots, '26 one 12-game run);
Porziņģis .167 / .228 (most scattered in the top 100). Medians .050 / .120. Commissioner: Kawhi is both by year — yes;
Wemby may be more scattered than any (his rookie year is; pooled with later years he isn't).
Applied 2026-10-12 (loaded to the site): per-game chance q = 1 − scattered rate (shrunk to the median, 40 games),
zero-week chance = 1 − (games share ÷ q), so expected games are unchanged. Shown PROJ MAX / low / high = his weeks when
he plays (e_on / p25_on / p90_on). Before → after shown PROJ MAX: LaMelo 26.8 → 33.1, Embiid 29.7 → 37.6, Porziņģis
20.4 → 27.8, Kawhi 30.8 → 34.7, Franz 26.8 → 30.9, Jaylen Brown 30.4 → 33.4, Wemby 43.8 → 47.9, Jokić 48.5 → 52.8.
Season value (ranking, bid guide) moved the other way for stretch-missers, since their missed time is now whole weeks:
LaMelo 26.8 → 23.7 (rank 82 → 102), Franz 26.8 → 24.1 (83 → 95), Embiid 29.7 → 27.7 (49 → 53); steady players rose
(Jaylen Brown 42 → 33, Kawhi 35 → 32). Open: a whole week out can be benched around (lineups are weekly), so counting
those weeks as zeros may undervalue stretch-missers in the season value.

## Upside (MAX ÷ AVG): mean or median? (2026-10-13)
Player page header shows MAX, AVG and UPSIDE = each week's best game ÷ his AVG (a violin of the weeks), ranked on one
number. Test: 552 player-season pairs ('23→'24, '24→'25, '25→'26), 15+ weeks in both, AVG ≥ 8.
- Same stat next season: mean r = 0.42, median r = 0.23.
- Predicting next season's mean (the one that adds up to points): from mean 0.42, from median 0.28.
- The mean is also exactly MAX ÷ AVG (MAX = AVG × mean upside); the median isn't.
Ruling: rank UPSIDE on the mean.

## 2026-10-15 · Projected stat lines on the site (player page wheel)
`scripts/projection_study/lines27.py` runs the same `pipeline.project` as run27.py for every veteran and saves the full
per-game line (pts, makes/attempts, rebounds, ast, stl, blk, tov, blkd, mpg) to `data/raw/projection_lines_2026_27.csv`;
`--post` loads it into `fantasy_pool.proj_line`. Check on the first run: 500 lines, fp identical to projections_2026_27.csv
for all (0 drift). The wheel before games = projected FP per game by group (default rules, + projected clutch), percentile
vs the top 120 by projected MAX. Rookies have no line (rookie model is fp-only) → wheel empty until they play. Rerun it
whenever the projections are rebuilt.

## Opponent, home/away and rest → one game's number (2026-10-18)

Commissioner's question: would the number under each game land closer if it knew the opponent? `scripts/projection_study/opp_effect.py`.
Baseline = his pre-game number under the site's rule (last season's FP/G moving onto this season's games, 1/14 per game
played). Every factor is known before tip-off: opponent's defensive rating / pace / net rating so far, the FP the
opponent gave up beyond players' own numbers so far (all blended from its last season, 1/14 per game), home, his team
on a back-to-back, opponent on a back-to-back. Fit '23–'25 (77,977 player-games), test '26 (26,471, never fit).

'26, actual FP minus his own number, by opponent fifth (lowest → highest):
- opponent defensive rating: −0.22 −0.30 +0.13 +0.92 +1.43
- opponent pace: −0.14 −0.12 +0.18 +0.76 +1.28
- FP the opponent gives up beyond expectation: −0.52 −0.24 +0.22 +0.92 +1.58
- opponent net rating: +1.50 +0.95 +0.02 +0.02 −0.53
- home +0.50 vs away +0.28; opponent on a back-to-back +0.60 vs +0.35; his own back-to-back +0.79 vs +0.30 (no penalty:
  the players who'd be hurt by it sit, and sitting is availability's job)

Same direction in all four seasons for opponent defense, pace, net, FP given up, home and opponent back-to-back. One
standard deviation of opponent: defense +1.4%, pace +1.0%, net −0.8%, FP given up +2.2%; home +3.0% vs away; opponent
back-to-back +2.2%. Softest vs toughest fifth of opponents ≈ 1.5–2 FP per game.
Accuracy, '26: average miss per game 6.485 → 6.466 FP, root-mean-square 8.331 → 8.290. Real but small next to game-to-game
swing (~8 FP).
Rerun with team ratings computed from box scores (the site's way) and every team starting at the league average
(1/14 per game, no last season): defense +2.8%, pace +1.7%, net −1.1% per SD, home +3.0%, opponent back-to-back +2.2%,
same direction all four seasons; '26 average miss 6.498 → 6.486. Wired in 2026-10-18 (`backend/fantasy_2026_27/opponent.py`).

## Games cut short (2026-10-26)
Jaren Jackson Jr. (10 min) and Markkanen (6 min) left hurt Monday; 1+ Game % had counted any game. `injury_exit.py`
(box scores '21–'26, players with 10+ games and a 20+ minute median on a team): a game under 40% of his median minutes
= cut short. Share of played games: '21 1.8%, '22 2.0%, '23 2.0%, '24 1.8%, '25 1.9%, '26 2.3%. Points in it: 11% of
his average (median). Plays his team's next 1 / 2 / 3 games: 59 / 64 / 65% after a short game, 94 / 92 / 90% after a
full one. Short then missed the next game (an exit): 0.6–1.1%. Wired in: 1+ Game % = chance of a healthy game, the
weekly projection's per-game chances (`lineup.healthy_chances`).

## Bench-tier one-week pickups: games vs swing (2026-11-08)

`scripts/projection_study/swing_pickup.py`. Commissioner: what makes a high-variance bench player (ranked 70–125) a
good pickup for a week? '22–'26, every week; band = ranked 70–125 by season points per game × availability (3+ games);
target = next week's score (best game, 0 if he sat). 110 weeks, 6,160 player-weeks (early season = 20 weeks, 1,120).

**Games next week are the big lever.** Same level (~17 a game): 2 games → 19.5 next week, 3 → 22.1, 4 → 23.6.

| Pick by | Top-5 next week (all / early) | Pairs right (all / early) |
|---|---|---|
| Level only | 24.1 / 23.3 | 54.1% / 53.8% |
| Expected best, flat swing (35%) | 23.9 / 22.4 | 56.3% / 55.5% |
| Expected best, own swing | 24.1 / 21.8 | 56.4% / 54.5% |
| Expected best, own swing pulled to 35% (12 games) | 23.8 / 21.5 | 56.7% / 55.2% |
| Best possible | 39.8 / 38.7 | |

Same level, split by own swing — actual next week minus the flat projection: steady +0.6, middle +0.7, swingy +1.8
(all weeks). Early season (3–6 weeks known): steady +1.3, middle +0.1, swingy +0.7 — swing from ~10 games is noise.
- Swing is real over a season (~+1 a week for the swingiest third) but not readable yet in November.
- Picking among the band is mostly noise (~55% of pairs right, top 5 ≈ 24 vs 40 possible).
- Rule for now: among bench-tier free agents, take the best level on a 4-game team; swing is a tiebreaker later in
  the season.

### Same band, every factor the commissioner named, raw box scores only (2026-11-08, evening)

`scripts/projection_study/pickup_factors.py`. Same band and target; baseline = season pts/game × availability with the
week's game count, flat 35% swing. Nothing from the site's projection. Rows = actual next week minus baseline (FP);
the overall average is about +1.8, so read the spread across groups. Players who missed their team's last game (not a
coach's decision) split off first; everything after is players who played it. "Early" = weeks 3–6 (20 weeks, noisy).

| Factor | Low group → high group (all weeks) | Early | Read |
|---|---|---|---|
| He missed his team's last game | played +1.8 · missed −6.6 | +1.6 · −8.3 | biggest by far |
| His minutes, last 2 weeks vs season (fifths) | −0.4, 1.7, 2.1, 2.2, **3.7** | −2.0 … 1.5 | ~4-point spread; down 2+ min is bad |
| Games next week (2 / 3 / 4) | 0.2 / 0.9 / 1.4 on top of the formula | −1.0 / 0.9 / 1.2 | 2 → 4 games = 19.4 → 23.6 actual |
| Own swing (fifths) | 0.3, 1.8, 1.7, 2.2, **3.1** | 0.8 … 2.5 | ~2.7 spread; the flat swing undercounts it |
| Opponents' FP allowed next week (fifths) | 0.8, 1.7, 2.0, 2.1, **2.5** | 0.8 … 2.4 | ~1.8 softest vs toughest |
| Minutes swing (fifths) | 1.2, 2.0, 1.4, 2.3, 2.1 | flat | upside, not a penalty |
| Heaviest-usage teammate (fifths) | 1.9, 2.1, 2.2, 1.4, 1.5 | — | small, ~−0.6 with a ball-dominant star |
| Teammates freshly out, minutes freed (none / ≤25 / 25–45 / 45+) | 1.8 / 1.9 / 2.0 / 1.6 | 1.9 … 0.5 | nothing |
| Same-position teammates out (none / ≤25 / 25+) | 1.7 / 1.9 / 2.3 | 1.9 / 0.2 / 1.0 | small, not early |
| Own usage, fouls per 36 | flat | flat | nothing |

Freed minutes = teammates with 15+ mpg over their last 10 who played one of the team's 3 games before the last and missed
the last (not a coach's decision). First run counted his own minutes as freed (made it look negative) — fixed.

Opponents, not averaged (commissioner: a week is his best game). Softest third of opponents by FP allowed so far =
"soft". His best game next week (actual, FP), by his games × soft games (played his team's last game):
| Games | 0 soft | 1 | 2 | 3+ |
|---|---|---|---|---|
| 2 | 19.6 | 20.4 | 21.1 | — |
| 3 | 21.9 | 23.0 | 22.9 | 24.1 |
| 4 | 23.1 | 24.0 | 24.4 | 25.1 |
Each soft game adds ~0.7 to the best game; 0 → 3 soft ≈ +2.0–2.2 at the same game count. Softest single opponent by
tenths: +0.5 … +2.9 vs baseline (noisy middle); toughest single opponent hurts little (+1.2 → +2.4 by fifths).

## Weekly blend backtest: prior + last 4 finished weeks (2026-11-30)
Commissioner's ask: keep "prior + recent" but find the best weights; recent counted in **finished weeks** (a week is
done Monday 12:00 am). Scripts: `scripts/projection_study/weekly_blend/` (build → bt → grid → test).
- Data: every regular-season game '24–'27 (through 2026-11-25) scored with the site's live rules; preseason number =
  the projection pipeline + 3-season clutch for '24–'26, the site's PROJ AVG for '27. Each player-week from Week 2 on
  predicted from finished weeks only. Fit on '24+'25; '26 and '27 held out.
- Target: his best game that week (the weekly score), via best-of-n with his own swing (same for every candidate),
  plus his per-game average that week.
- Preseason levels vs the season: '24 +1.3 low, '25 +0.2, '26 +0.2, **'27 1.2 high so far**.

| Formula | best-game miss '24 / '25 / **'26 / '27** | per-game miss '26 / '27 |
|---|---|---|
| Current (25% preseason + 75% last 4 calendar weeks incl. this one; under 4 games = preseason) | 6.78 / 7.01 / **6.96 / 6.85** | 5.05 / 5.02 |
| Preseason only | 7.45 / 7.45 / 7.75 / 7.40 | 5.69 / 5.49 |
| Season average only | 6.74 / 6.88 / 6.95 / 7.11 | 5.05 / 5.09 |
| **Prior = preseason worth 15 games + season so far; 70% prior + 30% last 4 finished weeks** | 6.49 / 6.57 / **6.64 / 6.63** | 4.89 / 4.85 |
| Same, preseason worth 10 games | 6.49 / 6.57 / 6.64 / 6.62 | 4.88 / 4.83 |
| Decaying average (preseason worth 4 games, each older week ×0.9) | 6.49 / 6.59 / 6.64 / 6.63 | 4.89 / 4.85 |

Winner (best on the fit seasons, holds on both held-out ones): ~4–5% smaller misses. The current rule leans 75% on
~3 weeks (at Monday the window's 4th week is the empty current one) and drops the rest of the season. Grid: preseason
worth 0–50 games, last 1–6 weeks, 0–100% on the prior; a 3-way tie near the top, so the exact numbers barely matter.
Not on the site yet.

### Univariate views, held-out '26 + '27 (2026-11-30)
Best-game miss, current → new (all 10,104 player-weeks: 6.94 → 6.63). Tier = preseason rank that season; minutes =
his season-to-date MPG going into the week; archetypes = 7 clusters of per-36 profiles (PTS, REB, AST, STL, BLK, 3PM,
FTA, TOV; player-seasons with 300+ min), named from their centers. New is better in **every** slice:
- Tier: 1–25 9.77 → 9.65 (−1%), 26–100 7.88 → 7.59 (−4%), 101–150 7.17 → 6.88 (−4%), 151+ 6.42 → 6.09 (−5%).
- Position: G −4%, F −4%, C −5%. Position × tier: every one of the 12 cells better (−1% to −6%; smallest = top 25).
- Minutes: 32+ −1.5%, 24–32 −4%, under 24 −6% (and its −0.8 lean shrinks to −0.2).
- Archetype: star creator −2%, scorer −3%, steals specialist −3%, low-usage role −4%, 3-pt shooter −4%,
  playmaker −5%, rim big −5%, under 300 min −8%.
- Leans stay under ±0.35 in every slice except F top 25 (both formulas project ~1.25 too high).
- Own weights per tier (fit '24+'25): top 25 → preseason worth 25 games, last 6 weeks, 80% prior; held out it gains
  0.03 over the general formula. Not worth a second rule: one formula for everyone.

### Clutch split out (2026-11-30, commissioner: "clutch is pure noise")
Graded on **clutch-free** points; clutch is its own adjustment added on top. (`nc.py`, `clutch.py`, `clutch_fit.py`)
- Blend refit on clutch-free points (fit '24+'25): same shape, preseason worth **10** games (was 15), **70%** prior,
  last **4** finished weeks. Best-game miss '24 / '25 / '26 / '27: current 6.00 / 6.18 / 6.16 / 6.11 → new
  5.73 / 5.80 / 5.86 / 5.88 (15 games: 5.74 / 5.80 / 5.86 / 5.89 — a tie).
- Clutch adjustment, as of each Monday, predicting his clutch points per game the rest of the season (14,425
  player-weeks; held-out '26+'27; in fantasy points, 2 per clutch point; actual average 0.70 a game):
  league average 0.65 miss · his 3 seasons before (what the build uses) 0.50 · his season so far 0.57 ·
  league clutch share (3.57%) × his points this season 0.42 · **0.028 × PTS/G + 0.11 × clutch/G this season +
  0.26 × clutch/G over the 3 seasons before − 0.07 (clutch points per game) 0.39**.
  Points per game is the single best predictor (FGA close behind; FTA, minutes, 3PM, AST, TOV weaker); adding AST or
  TOV or all 12 stats gains ≤ 0.005. Minutes add nothing once points are in.
  By scorer: 20+ PPG 0.96 → 0.83 (actual 2.3 a game), 10–20 0.57 → 0.48, under 10 0.37 → 0.25.

## Chance of playing 1+ game this week, refit (2026-11-30)
Saved projection check, Weeks 1–6 (3,312 player-weeks): said 30–40% played 11%, 40–50% → 16%, 50–60% → 32%,
60–70% → 39%; 70–95% on target; 95–98% → 75%, 98–99.5% → 82%, 99.5%+ → 92%. Cause: each game an independent coin flip
(a healthy player never lost a whole week; a player missing games came back too fast).
Fit (`play.py`, `playfit.py`): every pool player-week '24–'26 (30,443), as of Monday: q = share of his team's last 20
games played, streak = games missed in a row going in (cap 6), k = games that week; outcome = played 1+.
Logistic: 2.4036 + 0.1874·logit(q) + 0.337·(k−3, ±2) + streak step (−1.44, −1.96, −2.39, −2.57, −2.85, −3.45 for 1…6+)
+ 0.2509·logit(q) at streak 0. Log loss current → new: fit 0.482 → 0.314, '27 check 0.366 → 0.258.
'27 calibration current → new: 9% said → 21% played vs 17% → 14%; 39 → 58 vs 40 → 33; 60 → 80 vs 60 → 58;
97 → 87 vs 97 → 98; 100 → 98 vs 98 → 99.
