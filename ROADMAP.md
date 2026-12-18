# Roadmap — Fantasy 2026-27

The plan of attack, decisions made, and decisions still open. Update this file as things land.

## TODO today (commissioner, 2026-12-13)
1. New fantasy sub page for current games. It's a page, not a subsite: instead of clicking "Matchup" you click
   "Recent games" or "NBA games", organized by actual NBA games instead of fantasy stats. It needs: daily / weekly
   views; fantasy impact by individual game, including live games in progress; top scorers daily (1 game); top
   scorers by week (MAX).
   Live (d28d084): NBA Games v1, `/games` — the day's games with each one's top 3, a box score page per game, leaders
   Daily / Weekly (DECISIONS "NBA Games page", 2026-12-13).
   2026-12-14: week row + day row with their own arrows, calendar with games per date, NBA teams in the top 3 and the
   leaders. Commissioner: likes the function and format; **next: a massive style upgrade** (function and format stay).
   2026-12-14: style upgrade built, the "arena lite" look (commissioner picked it of three): score strips lit in each
   NBA team's color with an orange slash, columns and leader rows washed in team color; the box score's strip too.
   2026-12-15: owners on NBA Games are the team that had him that week (Service Time), not today's roster.
2. Rework the player pop-up again and nail it. What the site really lacks is a way to track how players are doing
   RIGHT NOW, in the last week or the current game; today that's convoluted and takes lots of pages (the player
   page). The pop-up needs to carry some info from the last game, on desktop and mobile, without bloating the
   limited room it has.
   Live (d28d084): the week strip at the bottom now scrolls through every week, played weeks showing MAX and each
   game's points (DECISIONS "Player page", 2026-12-13). Same height as before.
3. Look at how we do live updates on the site, and how the page updates while a user is connected in various
   states. Does tab active / inactive matter?
4. Minor bug fixes / enhancements in the mid-season report.

Rules page cleanup (2026-12-17, commissioner): IR and Trades get their own sections (IR weeks, coming off, no trades; propose → they make their own roster legal → commissioner), prize pool from the live pot with weekly ties split, drops exclude IR-locked players, schedule reads "balanced: …" not the setting name. Trades: nobody on IR can be traded; weekly prize ties split (DECISIONS "Trades", "Prize pool"). Then rebuilt graphics-first: big graphic + one sentence per rule-named section, fine print in click-to-open rows, G/F/C marked on player scoring and TM on team scoring (DESIGN "Rules page").

Trades page visual update (2026-12-14, commissioner picked the "arena" look): every trade is one tile in the two
teams' colors with a status slash, players on name plates with their numbers as of the trade, dead offers folded,
setup tests hidden (DECISIONS "Trades", 2026-12-14).

Critical, shipped alone (6f80e58): traded players (Porter Jr. BKN → NOP and 7 others) kept their old team until the
4 AM nightly, so their new team's live game was missing from Matchup. Now they move the moment a box score shows the
new team, and the week keeps both teams' games (DECISIONS "One truth per fact", 2026-12-13).

Over all of these: what data do they need, and do they bring the deadline for a new server much closer?

## TODO tomorrow: database cleanup (deferred 2026-11-30)
Extra live snapshots from the second copy (Nov 23–30, ~2x rows per game minute in nba_live_snapshots) are still in the
table. One-time cleanup, run by the commissioner in the Railway console: backup first, `df -h` check, small batches,
CHECKPOINT between (see the disk TODO below). Never in startup code.

## TODO next season (2027-28) (commissioner, 2026-12-11)
**Positional flexibility, research first.** Today every player has exactly one position: the pool's role-based G / F / C
(league vote 2026-10-17, DECISIONS "Positions"). Research letting a player qualify at more than one: how he would earn
each spot (games or minutes in that role, the official listing, combo labels like G-F), and what it changes:
replacement levels, PROJ MAX by position, Rec bid and draft prices, legal lineups, Flex, and lineup locks. Bring the
findings to the league before the 2027-28 draft.

**The NBA Cup final counts.** Rule for next year: the Cup final counts as a regular-season game for fantasy, so its stats score and it counts in
game counts. In 2026-27 it doesn't: the final (0062600001, BOS–SAS, Dec 11) is stored as game_type `cup_final`, and
every fantasy query reads only `regular`, so it scored nothing. To do: count `cup_final` everywhere fantasy reads
`game_type = 'regular'` (scoring, week game counts, projections' weeks: the two finalists play 83, unknown until the
semis, like the other knockout placeholders) and write it into the league rules.

## Logo (live 2026-11-30, interim files)
Live from the artist's interim vector files (LBRT_Logo_12-1-26/); final SVGs are coming. To swap them in: drop the
new folder in the repo root, then rebuild from the new Logo_1 / Logo_2 SVGs the same way —
`frontend/public/brand/lbrt-wordmark.svg` and `lbrt-logo.svg` (stroke white, line widths × 0.95, viewBox fitted to the
drawing), `lbrt-wordmark-small.svg` (× 0.65, for the ~90 px top bar: full weight closes the double-line gaps under
~200 px), and the tab / home-screen icons from the main tree. Gold, rim and halo are theme tokens (--logo-*); the
SVG is only the shape.
**Also do with the final files:** try different colours in the bonsai (commissioner's request, 2026-11-30) and show options. Theme inspiration: the Pablo Torre Finds Out cover — black ground, neon line art in several colours at once (red, blue, green, cyan, magenta wireframes), the title in glowing yellow. The retro colours are what he wants to explore. So try the bonsai's rings / branches in separate retro neon colours with LBRT staying yellow-gold, not just one gold. Plus a white version. Glow: don't default to a plain neon blur. He likes the artist's own treatment (a pale-to-deep gradient sheen per colour, thin dark rim, faint warm halo), so try the retro colours done that way, and vary how the glow is done.

## NBA team projection: 7 stats drawn together (built 2026-12-05)
Every place a TEAM is projected (week projection, win chance, a game in progress, the number under each game, the
weekly projection log, preseason PROJ MAX / MAX low / high) draws its 7 scoring stats together with the 2017-26 shape
and scores them by the rules (`team_game.py`; DECISIONS 2026-12-05). Preseason PROJ MAX / low / high are stored: they
pick up the new shape only when the team pool is reloaded (commissioner's call); their weeks (game counts, PROJ
MAX) follow the schedule after every injury pull since 2026-12-07, like players'. Injury pulls: ESPN 403s the server
since Dec 2 — backups since 2026-12-07 (second ESPN host; Mac relay `scripts/injury_relay.py`, launchd
net.lbrt.injury-relay, every 15 min while the Mac is awake). Shape rebuild:
`scripts/team_game_shape/` (extract.py → official.py → build.py → fit.py, TEAM_SHAPE_DATA = a scratch folder).

## TODO FIRST: every background job safe with two app copies (2026-11-30)
From the Nov 23 deploy until the 2026-11-30 crash, a second full copy of the app ran (cause unknown — not a settings
change, nothing on the Mac). Every timer job ran twice. Doubled: nba_injury_events (298 extra, fixed: unique rule +
ON CONFLICT) and nba_live_snapshots (~2x rows per game minute since 11-23, NOT fixed, extras still in the table).
Clean (one row per thing, or one-at-a-time lock): rosters, lineups, transactions, waivers, projections, box scores,
schedule sync, nightly. **To do:** make every job that writes on its own correct with two copies running — live
snapshots (live.py insert), lineup locks, live pull, feed probe, mid-season live rebuild, snapshots — by one-row-per-thing
or a one-at-a-time lock. Prove it by running two copies at once against a backup copy (never live). No row-rewriting
cleanup in startup code (that crashed the site 2026-11-30); one-time cleanups run once, by the commissioner.

## TODO mid-December: database disk (2026-11-27)
The Railway volume is capped at 500 MB (434 MB usable) and won't be raised. 2026-11-27, after compacting nba_live_raw,
nba_shot_charts and nba_player_games: 143 MB free. It shrinks ~4 MB per game night, almost all nba_live_snapshots
(nothing deletes them) → tight around early January. **Mid-December, pick one:** another one-time trim (snapshots older
than 3 days, as on 2026-11-25), or the code change that deletes a game's snapshots 3 days after it ends. Never one big
DELETE on a near-full disk (that crashed the site 2026-11-25): check `df -h /var/lib/postgresql/data` first, go in small
steps, CHECKPOINT between, and take a local backup (backups/db/) first.

## Pickups for winless teams (built 2026-11-08)
Roster's collapsed Pickups card, 0-3 and worse only (DECISIONS.md 2026-11-08): Start / Add / Drop from the week
projection; free agents only if they'd count that week (waiver timing). Backtest: PROJECTIONS.md "Bench-tier one-week
pickups" — games that week are the lever; swing only reads late in the season.
- Next: check it against the live 0-3 teams Monday before lock; phone layout.
- Mid-season report: draft artifact approved 2026-11-09 (awards, All-Fantasy, superlatives); pickups are NOT part
  of it. Final edits by weeks 7–8, cut off after week 9; an End of Season Report follows the regular season. Later
  it moves into the site as a Recap tab. Every award's rule, the build steps and the site plan:
  `scripts/midseason_report/README.md`.

## Injury log (2026-10-30)
- Done: every injury report change (listed, status change, return date moved, cleared) is saved by the injury sync
  and shown in the Transaction Log's Injuries tab. Logged from 10/30 on.

## Site pass: speed, phone tables, mismatches (2026-10-29)
- Done: phone Schedule views (Matchup / Players / Roster), Players header row floats under the site bar, claim order
  frozen at each period's first lock, trades labeled as trades, Central dates everywhere, rebuilds run once
  (single-flight) instead of once per viewer, stats meta endpoint + caching, fonts trimmed. Before/after write-up:
  https://claude.ai/artifact/3kyyoDZUkeLXVqdRw4Pphy
- Open: Shooting "By zone" is still 2025-26 — the nba-pipeline nightly never runs `export_breakdown.py` / uploads
  `shot-breakdown`, and its model v10 must run for 2026-27 first. Gravity stays 2025-26 (tabled).

## Rec bid rebuilt (2026-10-15)

- [x] One ratio, value to you (BIDDING_GUIDE.md, DECISIONS.md "Bid guide"): spare money split by gap over replacement
  for the spot he'd fill, against typical gaps at your other open starting spots; filled spot → Flex; bench-only → $1.
  Simulator: average finish 1.9 of 10 vs 3.5 for the old guide.

## TODO: prize pool buy-ins (2026-10-13)
$25 buy-ins. Paid: elbert (commissioner), Cody, geimstopp, nana (kachowlmao) (those three not on the site yet — listed
as extras), ItsATrap, Wonton (2026-10-13). Said they're in: darius (SilverSephiroth), Notre. Probably in: Mits, chika. Probably not: deco,
AwesomeusPrime.
Build (commissioner, 2026-10-13): a finance side of League Settings (commissioner only) — buy-in amount, who's paid
(per team), and the allocation: $ per regular-season week's top score + the playoff split (60/30/10, rounded to $5).
From that, a public Winnings page: the pot as it stands, each week's high-score winner and payout as weeks finish,
the playoff payouts, and each team's running total. Its own page — separate from Recap and Matchup. The Rules page
stays as it is (no change needed).
Scaffolded 2026-10-13 (/winnings): who's paid (commissioner toggles each team), extras (Cody, geimstopp), pool →
regular season / playoffs, who collects each week + Champion / Runner-up / 3rd place, and a collapsed "if everyone had
paid in" table. Only paid teams collect. Still to do: buy-in / weekly / split editing (defaults $25 / $5 / 60-30-10),
each team's running total. Note: with a small pool the weekly prizes eat it all (today $75 → $0 for playoffs).

## Stats: gravity (built 2026-10-19)
`/stats/gravity` — 2025-26, every rotation player on vs off: Offense = his teammates' shots, Defense = opponents' shots
against his team. Table: off → on shots / eFG / rim / mid / three, then distribution, shooting and total in points per 75
of the shooters' own FGA (sortable). Click a row: 3D surface of how much more / less often from each spot, flat map of
points per shot there, zone table. Data = static files in `frontend/public/gravity/2025-26/` from
`nba-pipeline/analysis/onoff_gravity_batch.py` (rerun it there to refresh). **Lineups and Defense are off the site**
(routes/nav/cards removed 2026-10-19): Lineups until its numbers are fixed; Defense was the notes pass — its code,
endpoints and the `nba_stats_notes` table stay so the notes are kept.

## Stats: defense, the commissioner's notes pass (built 2026-10-17)
`/stats/defense?team=MIN` — 2025-26, every team's defenders from the lineup possessions, facts only (no credit split
between teammates yet; the lift/stability/swap attempts in the 2026-10-17 session were rejected). Per player: DRtg raw
and adjusted for the offenses on the floor, the team without him, on − off, share of possessions vs top-30 / top-90
scorers and third-string units, opposing offense, lift / spread / stability across teammates. Pair matrices (DRtg
together, minutes together); click a pair for each one without the other and every third man. Notes boxes per player
and pair (admin only, table `nba_stats_notes`, `GET/POST /nba/admin/stats-notes`): the commissioner's eye-test read,
to be treated as truth when the next attribution method is built. Data: `nba-pipeline/models/defense_page.py --season
2025-26` → `backend/nba/defense_2025_26.json` (or upload as `defense`). Not in the nightly.

## Stats: shooting scoreboard (built 2026-10-15)

`/stats/shooting` — best and worst shot-makers: points added over what the league scores from the same shots,
2024-25 and 2025-26, season and min-attempts controls, best 25 / worst 25, names link to the player page. Data is
`GET /nba/stats/shot-value`, a static JSON (`backend/nba/shot_value_v7.json`) exported from nba-pipeline
`models/shot_value.py --version v7` (nine distance zones × five shot families, logistic, balanced to the league) and
`models/player_baseline.py` (skill / residual vs his own level on the other season). Rebuild by hand when the model
or the season data changes: run both scripts, then the export snippet in the pipeline notes, then commit the JSON.
Table (2026-10-15, second pass): the season's 300 biggest shot-takers, points added **per 75 possessions** as the
headline (possessions = team possessions from the play-by-play × his share of his team's minutes that game — an
estimate until 2025-26 lineups are built), expected and actual points per shot each with a percentile among the
300, a stacked shot-diet bar, every column sortable, best/worst-first toggle. Click a row for his shot chart: SVGs
drawn by `nba-pipeline/models/shot_chart_batch.py`, stored in `nba_shot_charts`, uploaded with
`scripts/upload_shot_charts.py --season 2025-26 --dir ../nba-pipeline/data/processed/2025_26/shot_charts`.
Next: exact possessions from lineups; per-type and per-zone leaders; a 2026-27
season once it has shots; a Stats entry in the top-bar product switcher instead of only the landing button.

Model update (2026-10-15, evening): v9 = v7 + the play's context (transition / semi-transition / half-court /
putback from `nba-pipeline/analysis/transition.py`, "sure" split, and context × three), fit on 2025-26 with the
possession walk run without lineups (`process/build_events.py --season 2025-26 --pbp …`, no `--segments`). Export is
now a script: `models/export_site.py --season 2025-26 --version v9 --baseline 2024-25 --out …/shot_value_v9.json`;
the route serves `shot_value_v9.json` when present, else v7.

## Stats: shot breakdown (built 2026-10-16)

`/stats/shooting/breakdown`: who gains or loses inside each piece of the shot model, top 300 shot-takers, 2025-26.
"By category": pick a split (distance zone, shot type, situation, shot clock) and a category; per player shots, share
of his shots, expected FG% (blue), FG%, points added, per 100 shots, with the league line. "By model piece": the change
in each player's points added when shot type (v8 → v7), situation (v7 → v9) and shot clock (v9 → v10) were added.
Uses v10 (zones × families × situation × shot clock). Data `GET /nba/stats/shot-breakdown` from nba-pipeline
`models/export_breakdown.py` (needs v7, v8, v9, v10 fits for the season). Not in the nightly yet.

## Stats: lineups (built 2026-10-16)

`/stats/lineups`: net rating (points scored − allowed per 100 possessions together) for every 1-, 2-, 3- and 5-man
group above a possession minimum (1,500 / 800 / 500 / 250 for a full season, scaled to games played in a season in
progress), with on/off for single players; group size toggle, team filter, sortable, 25 a page. Raw, not adjusted.
Keyed on player ids, names attached by id. Data `GET /nba/stats/lineups` from nba-pipeline `models/lineups.py`, in
the nightly. Next: adjusted plus-minus with the leverage-based attribution in `nba-pipeline/analysis/LEVERAGE.md`.

**Lineups page = the rotation visualizer** (`/stats/nba/lineups`, data `rot:<season>:<team>` from nba-pipeline
`models/rotations.py` in the nightly). Added 2026-12-17 (commissioner):
- **Trade buttons** per team-season: Whole season / Before / After each in-season trade that moved a player in the
  team's top 10 in minutes for it. Official dates and players come from nba.com's player movement feed: a row per
  game day in the 2026-27 manifest (`nba_api_tests/data/playermovement/`). The WNBA has no such feed, so no buttons.
- **No garbage time**: each moment averages only the games not yet in garbage time at that moment. The rule is the one
  in `nba-pipeline/analysis/EPA.md`: lead 14+ with ≤ 3:00 left, 18+ with ≤ 6:00, 23+ with ≤ 12:00, or the leader's
  bench pull; from then to the end of regulation. It covers 196 of 395 games so far.
- **Trends**: the same grid as Rotation, but colored by the change in how often each player is on the floor at each
  moment: the last 10 of the chosen games vs the 10 before. Red = more, blue = less. Garbage time is always out. Full
  color = significant (permutation test on the 2.5-minute window, p ≤ 0.05); the rest is faint. The row label is
  minutes per team game, before → after, with ▲/▼ when that change is significant.
- Control levels (commissioner): 1 team (big) · 2 Rotation | Trends (tabs) · 3 one quiet filter panel (dates, garbage
  time, trades, player filters).

## Stats: nightly refresh for 2026-27 (rigged 2026-10-15)

Shooting and Playmaking refresh every night at 05:30 Central from the commissioner's Mac (launchd →
`nba-pipeline/scripts/nightly_stats.sh`), posting into `nba_stats_json`; routes serve the DB row over the static file.
Details in NIGHTLY.md "Stats pages refresh". Rebounding stays 2024-25 until lineups exist for a season in progress.
EPA model: plan written in `nba-pipeline/analysis/EPA.md`, not started.

## Stats: directory and playmaking (built 2026-10-15, evening)

`/stats` — the directory: one card per stats page (Shooting, Rebounding, Playmaking) with the season and a one-line
description; the landing page's Stats button goes here; `StatsNav` carries all three. `/stats/playmaking` — Box
Creation (Ben Taylor, Thinking Basketball / Backpicks, the public 2017 form via Nylon Calculus; Taylor's later
cross-era revision is Patreon-only): 0.1843·Ast + 0.0969·(Pts+TOV) − 2.3021·prof + 0.0582·Ast·(Pts+TOV)·prof −
1.1942, per 100 possessions, prof = (2/(1+e^−3PA) − 1)·3P%. Every player with 500+ minutes, 25 a page, sortable;
click a row for the formula's pieces as a waterfall and his inputs. Data `GET /nba/stats/playmaking`, static
`backend/nba/box_creation_2025_26.json` from nba-pipeline `models/box_creation.py --season 2025-26` (daily
leaguedashplayerstats Base pulls for the counting stats; possessions as on the shooting page). Rebuild: run, copy, commit.

## Stats: rebounding (built 2026-10-15)

`/stats/rebounding` — every player with 400+ live rebound chances on the floor in 2024-25 (the season with lineups),
defense or offense, 25 a page, every column sortable, best/worst-first. Per player: his own share of the chances and
his team's rebound rate, each as expected from the shot alone (league rate for that miss distance), expected from the
other nine on the floor (an average player in his spot), and actual; effect = actual − other nine, in points and in
boards; for teammates = team effect − own effect (box-out vs steal). Expected numbers italic, actual upright. Click a
row: the right panel decomposes him — three bars for team rate, three for his share, who comes down with it (him /
teammates / the other side, expected vs actual), and team rate by miss distance. Data is `GET /nba/stats/rebounding`,
a static JSON (`backend/nba/rebounding_2024_25.json`) from nba-pipeline `models/rebounding_v2.py` (ridge logistic
with the players' bodies inside: team model with miss distance, the ten players' height / weight / wingspan and
their own terms; individual model with own body, teammates' and opponents' bodies, own / teammate / opponent terms)
then `models/rebounding_tables.py` (scores every chance, writes the csv, html and the json). Table (2026-10-15, second
pass): three groups — his share (model · shot, model · lineup, actual), team rate (same three), his effect (share pts,
team-rate pts, team boards); modeled numbers blue italic, actual white; rates carry %, effects carry pts. "model ·
lineup" = the other nine who were there plus a man of his size with average hands. Rebuild: run both, copy the json,
commit. A `StatsNav` row (Shooting · Rebounding) sits above both stats titles; stats never link into fantasy.
Model update (2026-10-15, evening): the miss's play context (transition / semi / half-court / putback) is in both
rebounding models (`rebounding_v2.py`), so "model · lineup" knows a transition miss from a set one; json rebuilt.
Not yet: 2025-26 (needs lineups), contested/uncontested, rebound location.

## Player page (built 2026-10-14)
`/players/:id` is back with the approved design (header cards + stats panel, Overview / Game Log / Transactions /
Availability), fed by `GET /players/{id}/page`. Later:
- [x] Extras: the LED shot chart (approved look = nba-pipeline/analysis/shot_chart.py's layers + colors), from `nba_shot_fields`
  (`GET /players/{id}/shots`), this season only (2026-27; empty board until games), built by `scripts/build_shot_fields.py --post`.
- [x] Shot chart fields built by the nightly job from the stored play-by-play (2026-10-14).
- [ ] Auto-add players who sign onto an NBA.com / ESPN roster (today: roster at build + anyone who plays a game).
- [ ] Phone layout (desktop only so far).

## Later: team hardwood headers (idea, 2026-10-13)
Player page header idea: panels drawn as each NBA team's real home floor (Boston's parquet, colors and patterns per
team). Tabled: no standard templates exist, so it needs real per-team designs before it's worth doing.

## Live games (built 2026-10-12)
backend/nba/live.py pulls the NBA live feed (Railway reads it fine): asleep until a minute before the next tip-off
(from our schedule), then every 30s while a game is on and every minute while a game past its tip time hasn't started
or finished: player lines, team defensive stats, clutch, score/status, the
live state (clock, clutch, on-court) and a per-pull snapshot (for the 30s updates); the raw feed is kept once per game
at the final. Matchup shows live rows (best-game bar vs tonight, updates pulse, on-court glow; NBA teams count from
the 4th) and refreshes every 30s with win % and projections. Tested on 2026-10-12 preseason games (MIN@NYK, SAS@UTA)
in a throwaway league (livetest — now off). Still to do: the nightly box score catch-up / 48-hour correction re-pull
(the live pull stops 30 minutes after a final), bench-pattern minutes model for live projections.

## Balanced matchup schedule (built; inputs editable 2026-10-14)
Past seasons live in `fantasy_manager_seasons` (League Settings → Past seasons); "Balanced by 3-season win %" is the default
matchup schedule and runs when the draft completes; League Settings → Matchups → "Balance every week" reruns it. Original notes:
Seed the 2026-27 matchup schedule so every team faces the same strength of schedule. Strength = a running average of
each manager's results over the last 3 fantasy seasons. 2026 (last season) finish, best to worst: 1 elbert (treble,
12-5, 1834.38 FPts), 2 cody done (Hot Shooters, 11-6, 1726.88), 3 deco (Decorations, 10-6, 1617.79), 4 wonton (10-6,
1641.24), 5 king midas (Kingmidasw, 9-7, 1491.13), 6 awesomeus prime (9-7, 1468.35), 7 nana (hannaioop, 9-7, 1494.01),
8 chika (chikaguya, 9-8, 1698.33), 9 mits (Mitsol, 5-11, 1460.89), 10 nacho (nachodemacho, 4-12, 1283.48),
11 weinis (Weinis_, 2-15, 1171.54).
2025 season (commissioner's names): 1 wonton (Kung Fu Panda Coco Pops, 11-2, 7894.5),
2 elbert (el bane mercenario, 10-3, 8197.3), 3 mits (The Sassy Sloth Squad, 9-4, 8829.4), 4 notre (Notretower, 9-4,
8132.3), 5 nana (dick and friends, 8-5, 7019), 6 deco (Decorations, 7-6, 7743), 7 gashee (Team Normal, 7-6, 7720.1),
8 kitten? (Tang's Discord Cats, 6-7, 7385.4), 9 cody (Real Fowl, 6-7, 7034.6), 10 silversephiroth/darius
(SilverSephiroth, 4-9, 6534.1), 11 chika (jordan poole fan club: revitalization, 4-9, 6487), 12 reptar (Decorations slayer, 4-9, 6223.3), 13 lunar (zuotiandenixi, 3-10, 6020.3), 14 weinis (Weinis_,
3-10, 5423.8).
2024 season: 1 elbert (elk berts, 13-5, 15926.1), 2 reptar (steve reptar, 13-5, 15611.3),
3 deco (Pogsketball, 11-7, 15223), 4 mits (POGGIES THE EMPIRE STRIKES BACK, 11-7, 15137.8), 5 wonton (Flaunting
Boomerang Godzillas, 9-9, 14995.6), 6 chika (jordan poole fanclub, 9-9, 14772.2), 7 nana (hannaioop, 9-9, 13756.2),
8 lunar (zuotiandenixi, 8-10, 13530.2), 9 cody (Not reptar for way too long man, 4-14, 13793.8), 10 weinis (Weinis_,
3-15, 13308.7).
All three seasons in. League sizes differ (11 / 14 / 10
teams) and so do point scales, so strength should use rank / win % per season, not raw points. A manager missing from a
season counts as a .400 win % for that season (commissioner, 2026-10-12), so every strength is a 3-season average.

## TODO: fill missing player positions (2026-10-12)
Some players have no G/F/C (the box score lists positions for starters only, so a deep-bench player never gets one —
e.g. Jordan McLaughlin showed up positionless in the live demo). Order: (1) the official roster position
(nba-pipeline rosters/2026-27.csv has POSITION, HEIGHT, WEIGHT for every rostered player); (2) still missing → a
height / weight cluster model (fit on players whose G/F/C is known; nearest cluster gives the position). Runs as
part of the preseason setup with the projections (scripts/build_projections.py / load), so every player in the pool
— rookies and deep bench included — has a position before the draft; nothing fills it on the fly.

## Next: Players page (TODO, 2026-10-11)
- Match the Players Moves box to Roster's (drops' minus in red) and keep the two in sync — Roster's "Add players →"
  already hands its drops over. Then the commissioner signs off on Roster and reviews Players.

## Later: "doomsday prep" — run the site without an AI helper (TODO, 2026-10-11; not now)

If AI help goes away (banned, priced out, broke), the site has to keep running and be changeable by hand.
- **Future-proof:** freeze libraries — *light pass done 2026-10-11:* requirements.txt pinned to exact versions, Docker
  builds the frontend with `npm ci` (exact package-lock.json versions). Still open: pin the Docker base images to exact
  versions, pin package.json ranges; keep assets in the repo instead of hot-linked (NBA headshots
  and logos come from cdn.nba.com, fonts from Google Fonts); cut the manual steps (scripts run by hand, one-off loads);
  generalize the year-specific bits (the league header image, 2026_27 paths).
- **Documentation for what we know will change:** projections (rebuilding them each season), data loading / pulling /
  starting a new year, new player headshots and new team logos (expansion: Las Vegas, Seattle), the yearly league
  header image, and whatever else turns up while doing it.

## Backlog from the 2026-10-09 check-up (commissioner's calls)

Order: engineering foundation first (so nothing silently breaks), then the season-critical data jobs, then features.

**1. Engineering foundation**
- [x] Automated checks started (2026-10-09): `tests/` (pytest, no database) — scoring incl. the 100 cap, round robin
      (everyone once per cycle), roster fit / checkout seating, auction budgets + raises, joined-before-lock, Rec bid.
      Run on every push by `.github/workflows/checks.yml` (+ frontend lint and build). Run locally: `pytest`.
- [x] Setting-agnostic: scoring checks recompute 10 player + 3 team games from the CURRENT rules; auction / pool /
      Rec bid checks run across a spread of league setups (`tests/leagues.py`); schedule across 4–16 teams and 10–22 weeks.
- [x] Full flows on a throwaway Postgres (`tests/integration`, `scripts/test_db.sh`): add/drop, waivers + claims,
      dropped-after-lock still scores, added-after-lock waits, no stealing / overfilling. GitHub runs them too.
- [x] Check-up `GET /admin/health` + `python3 scripts/check_site.py` (run after deploys): pages answer and fast; projections,
      team curves and '23–'26 history built for the current rules; pool and rosters sane; box scores keeping up; waivers.
- [ ] More checks: waiver claim order by standings; draft start-to-finish.
- [ ] **When the scoring rules change** (the pipeline — `check_site.py` flags anything missed):
      1. `python3 scripts/build_projections.py --post` (player + team projections and team weekly curves)
      2. `POST /admin/history/build` ('23–'26 history)
      3. `python3 scripts/check_site.py` → all OK.
- [x] Railway: "Wait for CI" is on (a failing check blocks the deploy).
- [x] Log in on your phone (2026-10-11): account menu → QR code of a one-time link → confirm page → logged in (backend/phone_login.py, frontend/src/components/PhoneLogin.jsx). No setup needed. Logins last ~10.5 months (320 days).
- [x] Devices (2026-10-11): Account page (/account) → every logged-in device (device as the page itself reports it — iOS browsers claim Mac/Safari) (device · how · when · last active), Log out each / everywhere else (sessions table in backend/auth.py).
- [ ] DECISIONS.md — every ruling with its date (all-in, waivers, locks, transactions, roster rules…), so a later
      session or a changed mind starts from what was decided and why.

**2. Season-critical**
- [x] Nightly 2026-27 box scores + team stats + shot chart fields — **NIGHTLY.md** (built 2026-10-14, `backend/nba/nightly.py`, 4 AM CT) (shot clock violations, fast break, paint, turnovers, rebounds).
- [x] Schedule balance: even round-robins first, randomness only after.
- [x] Weekly win probability (2026-10-09): simulation + back-test on 2025-26 (WINPROB.md); live on Matchup and Home via GET /week/winprob; sanity checks in tests/test_winprob.py.
- [ ] Finished weeks frozen (low priority).

**3. Features**
- [ ] Graphical consistency across every page.
- [ ] Roster page upgrade (design first).
- [ ] Free-agent advisor on the Roster page (teams 3.5+ games behind only) — after the Roster redesign; rules in DECISIONS.md 2026-10-11.
- [x] IR (2026-10-09): league setting (default 1), extra spot, red/yellow dot + confirm, locked 4 weeks — see DECISIONS.md. Trades: a player on IR can't be traded (2026-12-17).
- [ ] Matchup page review.
- [ ] Matchup: view any team's matchup (pick a matchup), not just your own — separate from the All teams view.
- [ ] Power levels: a list of features to hide / strip back / lock behind higher permission (no "are you sure" safeguards).
- [x] League activity on Home (2026-10-10): GET /activity, rule in DECISIONS.md.
- [x] Recap page (2026-10-11): Draft Grades (frozen at draft completion), Draft Value (after Week 1: actual points added while each pick was yours, vs projected; biggest regret), and a tab per finished week (Weekly Report: best/worst, biggest/closest win, players of the week, free agents, versus projection, optional awards, standings + games behind). Each week's report is frozen when first built.
- [x] Playoffs follow League Settings live; automatic by team count (2026-10-11, DECISIONS.md).
- [ ] Phone support — very last.

Settled: mid-season NBA trades lagging is fine; no commissioner nominate safeguard.

## How we build now: core first, then one feature per round (2026-09-29)

Boil it down to the basics, test them in the replay sandbox until confident, then add **one**
feature, nitpick it, get confident, add the next. Everything else is switched off in
`frontend/src/components/fantasy/features.js` (off pages leave the nav and show "not in this
round"; in-page features too).

**Round 1 — core only:**
- Draft
- Players
- Roster, with **add/drop free and instant — no waivers** for this round (the weekly-waiver rules
  under "Decisions" wait for a later round)
- Scoring
- Schedule, matchups, standings
- Playoffs

**Off for now:** Trades, Transactions, Recap, Draft Recap, Team History, Team Settings,
notifications, player game-log/stat history, past-season pickers. Not built at all: waivers,
roster-cap rules beyond slot fit, IR, injuries, mid-season NBA transactions.

**TODO — design rules follow-ups (DESIGN.md 2026-10-04):** code still to match the doc — monochrome
position badges (TM slanted; position text only on FLX / BN), italic projected numerals, distinct button
looks per action type (main / add / filter / page / drop), section labels in the body face, times as
"7:30 PM CT" without UTC copy on the draft page, re-check gold vs orange leftovers.

**TODO — easter egg:** when LaMelo Ball is drafted, blast LaMelo's "Tweaker" from the right part of the
song.

**TODO — player first/last names:** two-line names split at the first space for now. Store the
NBA's own `firstName`/`familyName` (in the nba_api_tests box score files and the daily feed).

**TODO — projections:** no projected scores anywhere (Home, Matchup, Standings) until there's a real
projection method. When it exists, projections go into the matchups view.

**Round 1 still to build:** make draft picks (any team, in the sandbox), instant add/drop, and
point Standings / Matchup / Playoffs / Home at the real results engine instead of projections.

## The core idea

A **league** = season + calendar date + phase (`pre_draft → draft → regular_season → playoffs → done`).
- **Live league:** season 2026-27, date = today.
- **Test league (sandbox):** season 2025-26 (only option for now), date moved by an admin (date picker above every 2025-26 page, admins only: ‹ › day, +1 week, or pick a date).

Pages only see stats up to the league's date, so a test can't see the future. Testing a 2025-26 replay
exercises the exact same code as the live league — no separate mock path.

## Phases of work

1. **Shared NBA data layer** (`backend/nba/`, season-agnostic)
   - [x] Schedule: `nba_games` + daily 3 AM CT sync + change log (see "Schedule" below)
   - [x] Historical schedules 2022-23 → 2025-26: `scripts/load_historical_schedules.py --post` (from nba-pipeline / nba_api_tests parquet; needs pandas + pyarrow locally) → `POST /nba/admin/schedule/history`
   - [ ] Players + teams tables
   - [x] Box scores table `nba_player_games` + `scripts/load_historical_boxscores.py --post` (2022-23 → 2025-26 from local parquet). 2023-24 had silently failed (All-Star exhibition rows with garbage minutes); loader now skips All-Star games, 2023-24 loaded 2026-10-05.
   - [ ] **2021-22 backfill (5th season, for projections):** `nba-pipeline/pull/pull_schedule.py 2022` then `pull_box_score_traditional.py 2022` (stats.nba.com, ~2h), then `load_historical_schedules.py --post --season 2021-22` and `load_historical_boxscores.py --post --season 2021-22`. Older seasons (2020-21 short COVID season, 2019-20 bubble) skipped for now.
   - [ ] Pull only the 2025-26 games missing from both local sources (list printed by the loader)
   - [ ] Load all of 2025-26 (schedule + box scores) — already pulled locally in `~/PycharmProjects/nba_api_tests/data/` (parquet per game_id), load from there instead of re-pulling
   - [ ] ~2 prior seasons for draft rankings / "historical average"
   - [ ] Every attribute in FANTASY_SCORING.md (misc, hustle, tracking, defense dashboard, clutch, play-by-play) for **all loaded seasons (2022-23 → 2025-26)**, not just the live one — so advanced/historical scores can be computed for older years
   - [x] Real pool: `refresh_pool()` builds players (per-game averages, stats season = latest loaded) + 30 NBA teams from box scores; runs at boot while the pool is dummy, or `POST /fantasy/2026_27/admin/pool/refresh`. Refuses if live has rosters.
   - [x] Per-entity game log: actual fantasy points for played games, projection for scheduled ones (season avg after 10 games, else last season's), per-week totals — `GET /fantasy/2026_27/entity/{id}/games?season=`, shown on the player page
   - [x] Schedule page (`/fantasy/2026_27/schedule`): real games by fantasy week, games per NBA team
   - [x] Draft pool + projections for 2026-27 (2026-10-07; on prod 2026-10-07): `fantasy_pool` holds PROJ AVG, position, flags and each player's weekly-best curve; loading (`scripts/load_projections.py --post`) applies the curve to the 2026-27 schedule once and stores PROJ MAX + per-week projection (projections are made once, before the season). NBA Cup December games not yet scheduled are filled into the Cup week (each team to 82). Draft ranks on PROJ MAX. `GET /players` has `proj_avg` / `proj_max`.
   - [x] Player history '23–'26 (`history.py`, `fantasy_history`, `GET /players/{id}/history`, rebuild `POST /admin/history/build`): average weekly max, FP/G, best-game breakdown by category, weeks by game count, with the league's week rules. Players only; NBA teams later.
   - [x] BLKD (own shots blocked) for '23–'26 box scores from PlayerGameLogs (`load_historical_boxscores.py` now posts blkd/pfd). Prod done 2026-10-07: box scores '23–'26 reloaded with BLKD, history built (21 weeks/season, 522–573 players), 2026-27 pool + projections loaded (616 players, 552 with PROJ MAX).
   - [ ] Frontend: PROJ AVG / PROJ MAX in the draft room with a short glossary under the table; history + 2026-27 projection on the player page (built 2026-10-14: the seasons table carries the 2026-27 projection)
   - [x] **Projections linked to the scoring rules (2026-10-08)**: one command, `python3 scripts/build_projections.py [--status | --post | --rules local]` — rules from the site's GET /scoring, rebuilds the changed side (~25 s), loads players + NBA teams (with MAX low/high) stamped with the rules; site table `fantasy_proj_builds`, GET /scoring → `projections: {player, team: {stale, changes}}`. Open: show the stale notice to admins on a page.
   - [ ] **For the front-end thread — auction raises (2026-10-08):** raises must be at least 4% of the high bid (rounded up, $1 min; setting `auction_min_raise_pct`). The backend rejects smaller bids. DraftRoom's `next = lot.high_bid + 1` and "Bid +$5" buttons should use `lot.min_next` (smallest legal bid). The lot also carries `my_rec` (viewer's Rec bid for him) and `my_call` (`bid` / `pass` / `winning`); `auction.min_raise_pct` for the rules line. Settings page: add a "Minimum raise" row (`auction_min_raise_pct`, % of the high bid, 0–50, default 4) next to Minimum bid; the league settings API already accepts it.
   - [x] **Availability in PROJ MAX (2026-10-08)**: AVAILABILITY.md — expected games per player (season-ending injuries left out), clustered misses, current ESPN Out weeks zeroed; PROJ MAX / MAX low-high / draft rank / Rec bid include it, PROJ AVG doesn't. `proj_weeks[]` rows now carry `plays` (expected games he plays that week); `proj_week.avail` = {games, zero, q}.
   - [x] **Current injuries (2026-10-08)**: `backend/nba/injuries.py` pulls ESPN's injury feed — Mondays every 15 min 7 AM–11 PM CT, other days noon and 4 PM CT (+ 6 PM and 8 PM on game days since 2026-10-31), every day 1 AM, since 2026-10-30 (present state only; each sync replaces the table, unlisted = healthy), matched to our player ids. **For the front-end thread:** `GET /nba/injuries` (everyone listed) or `GET /nba/injuries?player_id=…` (`[]` = healthy) → `{status: Out / Day-To-Day / …, short: OUT / GTD, injury, return_date, comment, reported_at, synced_at}` — for the player card / draft list. Manual sync: `POST /nba/admin/injuries/sync`. **Injury-aware week (backend only, not on the pages yet):** `GET /fantasy/2026_27/team/{id}/week/outlook` = the `/week` view plus each player's `injury`, games marked `out` (Out, before ESPN's estimated return date; every game when there's none), `games_out`, and `projected` / `games_left` counting only games he's expected to play (Day-To-Day projects as usual). `/week` itself is unchanged.
   - [ ] **Handoff to the backend thread (2026-10-07)**: (1) reload prod projections with clutch — now `python3 scripts/build_projections.py --post` (was load_projections.py) (proj_week JSON now has `avg` with +2 per projected clutch point; SCORING_SCALE.md); (2) clutch as a scoring category in the app (`logic.SCORING`, FANTASY_SCORING.md) + nightly clutch pull (`scripts/pull_player_clutch.py` logic, by game day); (3) TEAM scoring draft 6 in the engine + TEAM projections (TEAM_SCORING.md, `team_draft4.py` / `team_proj` method) replacing point margin — per-team weekly-best curves now exported to nba-pipeline `data/raw/team_proj_week_2026_27.json`, keyed by team abbreviation, same shape as the players' proj_week (`e`/`p25`/`p90` for 1..10 games, `avg` = per-game projection), so TEAMs can go through `apply_schedule` and get MAX low/high; (4) ~~Rec bid in the draft room~~ done 2026-10-08 (`bid.py`: $1 + scale × (points over replacement)^1.25, fit to a whole-team mock auction; BIDDING_GUIDE.md) (formula + per-league replacement levels and going rate, `bid_guide.py`).
   - [ ] **TABLED — mid-season NBA transactions** (trades, signings, waivers): today a player's NBA team = team in his latest box score, so it lags until he plays for the new team. Plan: `nba_player_teams` history (player, team, effective date, source manual/box score); admin "player X → team Y from date Z" when a trade is announced; box scores auto-add the change as a backstop; new players join the pool on first game or by admin. Fantasy ownership unaffected. Replay gets 2025-26 trades from box scores for free.
2. **League engine**
   - [ ] League table: season, current date, phase; live + test leagues share code
   - [x] Fantasy weeks as date ranges (`fantasy_2026_27/weeks.py`, `GET /weeks?season=`); a game's week is derived from `game_date` at read time
   - [x] Matchup on real weeks + results (canvas v6, 2026-10-05)
   - [x] Standings, Home, Roster facelift on real results (2026-10-05)
   - [ ] Recap/Playoffs still use the fixed 19-week placeholder — switch them to `/weeks`
   - [ ] Weekly scoring from real box scores; replace the "projected per-game" stand-in in `frontend/src/components/fantasy/data.js`
   - [ ] Finalized weeks are frozen (results snapshotted) so later stat corrections / moved games don't rewrite history
3. **Sandbox controls (admin)**
   - [ ] New test league (pick season: 2025-26)
   - [ ] Advance to week N / rewind / reset
   - [ ] "Act as team X" — make any team's decisions at any phase
4. **Actions**
   - [ ] Draft: make picks (any team in test), auto-pick, draft order
   - [ ] Lineups / IR
   - [x] Add / drop, instant for now (2026-10-08): Players page cart → checkout pop-up, server checks the roster after the moves is legal (`POST /team/:id/checkout`, `transactions.py`; log in `fantasy_transactions`). No waiver wire yet — drops go straight back to the pool.
   - [x] Lineup history (2026-10-08, `etch.py`): the live roster is always changeable; each player's spot for a week is etched when he locks (or the week ends) and never rewritten. Dropped after locking → still counts that week; added after his lock → counts from next week; a spot etched full stays full (no second scorer). Replay clock moved back → un-etches weeks not over yet.
   - [x] Waivers (2026-10-08, `waivers.py`): a drop is real once the player was drafted or locked into a weekly lineup; a real drop puts him on waivers 2 days (live 48 h, replay 2 days on its clock) — nobody can just add him, teams claim (optional drop if it wins); settled lazily when the time is up, lowest in the standings wins (worst record, then fewest points). Add-then-drop before any lock isn't a real move: both leave the log, he's a free agent. Free agents stay instant. Players page: Waivers filter, Claim, Your claims.
   - [x] Transaction Log page (2026-10-08): real adds / drops per checkout and waiver claims won, by fantasy week, newest first; team + type filters; draft folded at the end.
   - [ ] Trades: propose / accept / reject, public
   - [x] Team settings save (name, abbreviation, picture, color) — live
   - [x] Playoffs: bracket from the standings (2 / 4 / 6 teams per the automatic playoffs), real scores per round, champion; sidebar link opens at the season's halfway point (2026-10-11)
   - [ ] Notifications (in-website only, instant, all off by default; prefs saved via `/notifications/settings`): injuries, IR reminders, trade offers to you, league trades, your claims, weekly recap (league activity + results; end-of-regular-season and playoffs recaps too), draft reminders. No matchup alerts, no announcements, no Discord DMs, no digests. The bell + notification list itself is still to build.
5. **Go live**
   - [ ] Daily box score job for 2026-27 (same 3 AM slot as the schedule)
   - [ ] Mock draft with the whole group in a test league
   - [ ] Reset live league, real draft

## Schedule (built)

- Source: NBA CDN full-season feed `scheduleLeagueV2_1.json` (same as `nba_api_tests/update_schedule.py`).
- Daily at **3:00 AM Central** inside the web app (`backend/nba/scheduler.py`); catch-up on boot if the last success is >24h old; Postgres advisory lock so only one instance syncs. `NBA_SYNC_DISABLED=1` turns it off.
- Moving games: upsert by `game_id`; date/time changes, TBD teams/times filled in, postponed/cancelled status all logged to `nba_game_changes`. Games missing from the feed are flagged (`missing_since`), never deleted, and restored if they come back. A feed with <90% of the stored games is refused (nothing written). Each sync is all-or-nothing.
- Unscheduled games (NBA Cup knockouts etc.) exist as rows with NULL teams/time until the feed fills them in.
- Admin: `GET /nba/admin/schedule/status`, `POST /nba/admin/schedule/sync`. Public: `GET /nba/schedule?season=&start=&end=&team=`.
- **Open risk:** cdn.nba.com returned 403 from the dev Mac on 2026-09-27. If Railway is blocked too, fallback is `python3 scripts/pull_nba_schedule.py --post` from a machine that can reach it (posts to `/nba/admin/schedule/ingest`). Check `nba_sync_runs` after the first deploy.

## Scoring engine (built 2026-10-07)
Scoring is data (`backend/fantasy_2026_27/scoring.py`): each league has its own player and team rulesets
(`fantasy_leagues.scoring`; NULL = today's rules), so a later season can score differently. A ruleset = a week mode
(`best_game` | `sum`) + components (`per_stat` stat × points, `threshold` / `bonus` with `below` or `at_least`).
One scorer (`score_game`) for every game; stat lines come from input sources (`player_line`: box score + any
`clutch_*` columns; `team_line`: score + `extra` defensive stats). A component whose stat isn't loaded scores 0 and
is reported as missing. Results, the week view and `/scoring` use the league's rules.
- [x] Default rules = player weights + clutch (+2 per clutch point) and TEAM draft 6 (best game) (2026-10-08).
  Inputs: `nba_player_games.clutch_pts`, `nba_team_game_stats`; `scripts/load_team_clutch.py` loads '23–'26 from
  nba-pipeline raw files + 2026-27 TEAM projections (`fantasy_team_pool`) from team_draft4.json. NBA teams have
  history, are on the draft list and in auto-pick, and have player-card tabs.
- [ ] Prod: run `load_team_clutch.py --post --team-proj …`, then POST /admin/history/build, then reload player
  projections with clutch (`load_projections.py --post`)
- [ ] Nightly in season: violations by day, TeamGameLogs Misc/Opponent, player clutch by day (pullers exist)
- [ ] TEAM weekly curve (per games-in-week) so teams get MAX low / high and per-week projections
- [ ] History, PROJ MAX and the draft board are still built with the default rules; rebuild per ruleset version
  when a league's rules change
- [ ] Pages: build Matchup contributions / Roster Points / player card / Rules columns from `/scoring` components
  (team rows show team components instead of Δ)

## Matchups (built 2026-10-07)
Round robin by default; the commissioner can set any regular-season week by hand in League Settings → Matchups
(`fantasy_leagues.matchups`, used by results, standings, Home and the week view).

## Box scores (plan)

Never re-pull what we already have. Every game is pulled at most a few times, ever.
- **History, loaded once from local files** (same source endpoint, `boxscoretraditionalv3`, full game only):
  - 2022-23, 2023-24, 2024-25: `nba-pipeline/data/raw/box_scores_traditional/trad_box_scores_YYYY_YY.parquet` — complete (1323–1327 games each).
  - 2025-26: union of `nba-pipeline` (827 games, through ~Mar 7) + `nba_api_tests/data/boxscore/traditional/<game_id>/players_p0.parquet` (1089 games). Then pull **only** the final games neither source has (Nov 8–27 gap, ~10 March games, play-in, playoffs) — not the whole season.
- **Daily (2026-27), right after the 3 AM schedule sync:** a `nba_box_pulls` table (game_id, pulled_at, pulls) tracks what's been fetched. Pull games that are `final` in `nba_games` and not yet pulled — usually 0–15 a night.
- **Stat corrections:** re-pull each game once more ~48h after it goes final, then it's frozen. Admin can force a re-pull of one game.
- **Where it runs:** stats.nba.com usually blocks cloud IPs; first try from Railway, and if blocked, a scheduled local script posts the rows (same pattern as the schedule fallback). Backoff 30→60→120s, 5s between requests, never concurrent.
- **Minutes played everywhere a game's stats show (noted 2026-10-11; player pop-up game log has MIN; Roster Schedule shows score · minutes; taken back OFF Matchup 2026-10-12 — too much info there; not on weekly recap cards).** Not in the fantasy breakdown — next to it, so a 1.5-point game reads as a bad game or a minutes limit / injury exit. `nba_player_games.minutes` is already loaded (lineup.py reads it). Places: Matchup best-game line ("Tue 1/13 vs ATL · 12 min"), Roster Points view, player pop-up game log, weekly recap player cards.

## Data notes

- Store the whole traditional box score per player-game even if scoring uses less: minutes, pts, FG/3PT/FT made+attempted, oreb, dreb, ast, stl, blk, tov, pf, +/-, started, DNP.
- Size: a season of box scores ≈ 27k player rows ≈ 10 MB — trivial for Railway Postgres. Play-by-play ≈ 100–200 MB/season; skip for fantasy (only buys shot charts — maybe badges later).
- stats.nba.com: patient backoff 30→60→120s, never concurrent pulls (`nba_api_tests/CLAUDE_CHECKLIST.md`). Often blocks cloud IPs — bulk history loads run locally.

## Decisions

**Scoring + format: locked in [FANTASY_SCORING.md](FANTASY_SCORING.md)** — weekly score = each player's best single game; basic box score decides matchups; advanced sub-components (hustle/tracking/defense/pbp) planned as a shadow score first.


Already defined in `~/PycharmProjects/nba-pipeline/fantasy/` — **confirm these still apply**:
- ~~Scoring~~ → superseded by FANTASY_SCORING.md (missed FT now −1.0, blocked −0.5 added).
- **Weeks** — built in `weeks.py`: Mon–Sun; week 1 = Monday on/before opening night; All-Star week + the week after fused into one (Fantrax); playoffs = Quarterfinals 1 wk, Semifinals 1 wk, Championship 2 wks (Fantrax). 2026-27 → 18 regular weeks (Oct 19 – Feb 28), playoffs Mar 1 – Mar 28.
  - **Confirm:** season end = "tankathon cutoff" from `fantasy_period_defn.py` (last regular-season game − 14 days, back to a Sunday → Mar 28, 2027) vs. running to the NBA's last day (Apr 11). Change `CUTOFF_DAYS` in `weeks.py`.
  - All-Star week for future schedules is detected from the no-games gap (verified against 2024-25) until the NBA lists the game.

Decided 2026-09-28:
- **NBA team slots:** point margin, totaled over the week. Balance vs. player points later.
- **Weekly lock:** rosters lock 5 minutes before the first game of each fantasy week; changes after the lock take effect the next week (server-enforced). Saved roster per week.
- **Adds are weekly — no instant pickups.** Waivers *and* free-agent adds both process once a week, at the same obscure overnight hour as the NBA sync (3 AM CT), before the week locks.
- **Claim order:** reverse standings.
- **Trades:** no review (no commissioner approval, no veto). Trade deadline = through the last week of the regular season (exact cutoff: the lock of the final regular-season week — confirm).
- **Notifications:** every category off by default. No exceptions.
- **IR slots** — done 2026-10-09 (see DECISIONS.md).

- **Waivers:** a dropped player sits on waivers for 1 week. Waiver claims process **Saturday morning** (3 AM CT).
- **Free agents:** unclaimed players become free agents, and free-agent adds process **Sunday night / Monday morning** (3 AM CT Monday), before the new week locks.
- **Playoffs scale with the number of teams** — bracket size and byes are derived from league size, not fixed (design detail for when playoffs get built; 6 teams → current 6-team, byes-for-1-&-2 layout).

Still open (design detail, not blocking):
- [x] IR: how many slots, who qualifies (default 1; red/yellow dot)
- [ ] Draft: order, pick timer, auto-pick
- [ ] Team abbreviation auto-generation / collisions
