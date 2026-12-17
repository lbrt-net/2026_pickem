# Decisions

Every call the commissioner has made about how the league and the site work, with the date. **Read this before
changing behavior.** If a decision changes, edit its entry (new date, what changed) — and the check that protects it
in the same commit. "Protected by" names the automated check (`tests/`); none = only this page remembers it.

---

## Matchup schedule

**2026-10-14 · Balanced by 3-season win % is the default** (League Settings → Season → Matchups; round robin is the
other choice). When the draft completes, the regular-season matchups are set so every team's opponents average about
the same strength: a manager's average win % over the last 3 seasons on record, a missed season = .400, new = .400;
byes as even as possible, extra byes on the strongest teams. Past seasons are data the commissioner edits (League
Settings → Past seasons, seeded from the 2023-24 / 2024-25 / 2025-26 standings); "Balance every week" reruns it. *Protected
by:* tests/integration/test_schedule_history.py, tests/test_schedule_balance.py.

## Player page

**2026-10-14 · Player pages are back** (they were pop-up only from 2026-10-11): `/players/:id`, built from the approved
design — card front · stats panel · card back, sections printed on the panel's frame (Overview · Game Log ·
Transactions · Availability · Extras = the LED shot chart, 2026-27 only like the stats panel). For this year's pool: the starting pool is the 616
players rostered when it was built (preseason rosters with two-ways and camp invites); it never shrinks, and anyone who
plays a game joins it. NBA teams (TM) get the same page and pop-up (2026-10-15): plain team-color frame, logo, the 7 TEAM scoring parts in place of the wheel; sections Overview, Game Log, Transactions. Card tier by career honors: MVP > All-NBA > All-Star > All-Defense > Plain. The stats panel shows MAX and AVG only (FLOOR / CEILING dropped 2026-10-15: they mostly repeat each other); the draft list keeps its MAX low – MAX high bar. The stats panel and the wheel show this season only (2026-27), blank until he plays; past seasons live in the tables below. Every percentile
counts only players with **20+ games, 20+ MPG and 500+ total minutes** that season (2026-10-15; was 10 / 10 / 250). Games
and minutes scale with how much of the season has been played (a quarter in: 5 games, 125 minutes); MPG doesn't.
Projected percentiles rank against the top 120 players by projected MAX (who get drafted and picked up), so a
100th-ranked player sits near the bottom. *Protected by:*
tests/integration/test_player_page.py.

**2026-12-13 · The pop-up's week strip scrolls through the whole season.** The strip at the bottom of the pop-up
holds every fantasy week, played and to come, and scrolls sideways: swipe on a phone; on a desktop drag it, scroll the
mouse wheel or press the arrow keys (one week per press), with ‹ › at the edges (hidden at either end). It opens with the
current week in view (3 played weeks before it on a desktop, 1 on a phone) and shaded. A played week shows its MAX
(his best game) big, each game's points in order below it (exact, "out" for a missed game, "N left" in the current
week), then the projection. A week to come shows its games and projection, as before. The strip keeps its height
(110 px, one line per row): short week names ("Week 18", "Championship"; the dates tell the two legs apart), and a
name or game list too long for its cell shrinks its own type instead of wrapping. The dot chart is unchanged.
*Protected by:* none.
2026-12-16 (Jimmy Butler, out all season): a player with no game played this season has his team's finished games
as missed in his game log, not still to come (every one had been "to come", so the strip drew his played weeks as weeks
not started: games + projection, e.g. "3 games 32.0" for a week he sat). A week he played none of so far, with the rest
of it inside his current Out (back after its last game to come, or no return date), is red "Out" in place of the
projection, like a week ruled out ahead of time. *Protected by:*
`test_player_page.py::test_no_games_yet_this_season_finished_games_are_missed`.

## NBA Games page

**2026-12-15 · NBA Games owners are the team that had him that week** (commissioner: "show the team that had
them historically via service time"). Every owner on the page — each game's top 3, Daily / Weekly leaders, the box
score (Team row and Inactive list too) — is the fantasy team whose lineup he was in for that game's fantasy week: the
lock record (Service Time), even if he's been traded or dropped since; in the week under way, roster players not
locked yet. In nobody's lineup that week (a free agent then, or added after his lock) = no owner. A week not begun yet:
today's roster. *Checks: tests/integration/test_games_page.py::test_owner_is_the_team_that_had_him_that_week.*

**2026-12-14 · NBA Games look: "arena lite"** (commissioner picked it of three looks on the same layout; lighter than
the Trades tile). A game's score strip is lit like the Trades tile: each NBA team's color strongest at its outer edge
(away left, home right), black in the middle, an orange slash behind the status, grain; each team's column of top 3
washed in its color from the top; the leaders' header black, each leader row washed from the left in his NBA team's
color. Black or near-black team colors use the second color when it's a real color, else a lifted grey; navy / deep
purple are lifted a little (nbaTeams.js `tone`). The box score page's strip is the same. No check (a look).

**2026-12-13 · NBA Games, version 1 (commissioner): one day at a time; each game shows its top 3; the leaders are
Daily or Weekly.** 2026-12-14 (commissioner): the week and the day are each their own row with their own arrows — week
‹ › = 7 days back / forward, day ‹ › = 1 day (which may stay in the same week) — and a calendar button to pick any
date, each date showing its number of NBA games (none = faded, not clickable); the day picked sets the week. Daily /
Weekly stays in the leaders box (it switches only the leaders). A page under Matchup in the sidebar (League: Home, Standings, Matchup, NBA Games; Recap moved down
to Other, above Draft; Winnings above Rules). The day's games, paged a day at a time (no week view, no page that grows
without end): each game's score and clock (live games refresh every 30 seconds, like Matchup) and each team's own top
3 fantasy scorers — its players and the NBA team itself (2026-12-14; a live NBA team isn't there before the 4th quarter
— not in the top 3, not in the leaders — and in the 4th shows its projected end in italics until final, the box score's Team row too), away team left, home team right, always 3 rows a team so every card is the same size (2026-12-13
rework: "top 3 by team"), and "Box score ›" along the bottom of the card; away left, home right at every width, phones
included (a narrow card shows the owner's icon without the abbreviation). Pictures are the
players' and NBA teams', not the fantasy teams'; an owner is shown as his fantasy team's icon and abbreviation. An
owned player's best game of the fantasy week so far is underlined (the game that counts). Beside the games, the
leaders (top 10; players and NBA teams alike, 2026-12-14): Daily = that day's best single games; Weekly = the fantasy week that day is in, one row per player at
his best game (MAX). Paging to Dec 14 moves Daily to Dec 14 and Weekly to the next week. Each leader: who he did it
against, the date, his owner, games played that week (GP), fantasy points; no stat line. Daily has no GP column (always 1). A game's page = its
fantasy box score, one team at a time (a team toggle, `?team=`, away first), one table so the Team row's owner and FP
line up with the players': the NBA team's block with its own header — its FP and its fantasy points by its own scoring
parts (<125, SCV, …); then the players' block, the players who dressed — FP (beside the owner, so it
shows on phones), MIN and fantasy points by category in the player page's game log order (Scoring / Playmaking / Boards
/ Stocks; a category that scored nothing is blank). A coach's-decision DNP stays a row; players not in the game at all
(inactive, didn't dress, not with the team: INACTIVE_ / DND_ / NWT_) are one short "Inactive" list under the table with
the reason and their owner. Room goes to the leaders first (commissioner, 2026-12-13): one column (phones) = the leaders, top 5, over the
games; wider, one column of games beside the leaders (top 10); wider still, two columns of games beside them. The box
score scrolls sideways
under the pinned names. Points come from the stored box scores (the live pull writes them during games); NBA teams use
the same rule as Matchup (`lineup.team_game_score`: before the 4th quarter only a pace, in italics). *Protected by:*
tests/integration/test_games_page.py, tests/test_team_game_score.py.

## Players page

**2026-12-14 · Actual windows are fantasy weeks; Schedule is a switch, not a view (commissioner).** Actual's windows:
Season / Last 2 weeks / Last 4 weeks / Last 6 weeks (whole Mon–Sun fantasy weeks, counted back from the week under
way); no day windows, no per-week columns. Every view shows MAX, AVG, GP, TOTAL in that order (Projected: PROJ MAX,
PROJ AVG, PROJ GP). A Points / Schedule switch picks the columns: Schedule shows a week's games (‹ › to change week)
in place of the numbers while the view (Actual + window, Projected, a past season), the filters and the sort stay as
they are, so the list keeps its order. Changing the window keeps the sort too. *Protected by:*
tests/integration/test_bars.py (windows).

## League rules

**2026-10-08 · Auction all-in is allowed.** A team can spend everything on one player. Once it can't afford the
minimum bid it's done; its roster is only who it won — nothing is filled in. Not a bug, don't flag it.
*Protected by:* `test_auction_and_pool.py` (no money / full roster → no bidding).

**2026-10-08 · Max bid = all the money you have left.** "Safe max" (keep the minimum for each other open spot) is
guidance only. *Protected by:* `test_max_bid_is_everything_left`.

**2026-10-08 · Minimum raise: a % of the high bid, rounded up, at least $1** (league setting, default 4%).
*Protected by:* `test_minimum_raise`.

**2026-10-08 · Add/drop is instant, through a review step.** Adds and drops collect into Moves, then a review pop-up
checks the roster after the moves is legal (no more players than spots, everyone fits a spot; going under is fine).
*Protected by:* integration `test_cannot_add_someone_elses_player_or_overfill`.

**2026-10-08 · Locks only affect moving players between spots (Roster page).** Any player can be dropped, locked or
not. A week's lineup is etched as each player locks (5 min before his first game; the test league treats the whole
game day as played): dropped after locking → still counts that week; added after his lock → counts from next week.
**THE ROSTER LOCK RECORD — carved in metal** (2026-10-24). Every spot locks when its player's first game of the week tips off (5 min before), IR spots the same; a spot with no player, or whose player's team has no game that week, locks when the week's last NBA team tips off its first game. At that moment one line is written to the lock record (fantasy_lock_ledger): week, fantasy team, spot, who was in it, when. Nothing else is ever written there, and in the live league the database refuses any edit, deletion or emptying, and refuses a second player in a spot. Every locked spot on every page and in scoring is read from that record alone. *Protected by:* integration `test_live_lock_record_can_never_be_changed_or_deleted`, `test_a_locked_spot_never_takes_a_second_player`. **A locked spot is permanent** (2026-10-24): no swap, add, drop or trade can write a player who joined after his lock into that week or push a locked player out of it (a Roster swap with a locked player did, from 2d77cbf until fdd9525 — Ty Jerome over James Harden). *Protected by:* `test_lineup_lock.py`, integration `test_dropped_after_his_lock…`, `test_added_after_his_lock…`, `test_swap_with_a_locked_player_never_writes_a_late_pickup…`, `test_lock_job_removes_a_late_pickup_row`.

**2026-10-26 · The week under way vs the roster** (Cody: LaMelo locked at G and dropped; Deni moved FLEX → G for week 3
fell out of week 2). (1) A locked spot never changes, even after a drop. (2) A player not locked yet keeps his spot this
week; only a move on this week's view changes it — moves for next week never touch this week. (3) A drop removes him
from both weeks; if he wasn't locked, his spot this week goes empty. (4) An add whose first game hasn't started takes an
open spot this week he can play (position, Flex, Bench), else starts next week. (5) An empty spot is always legal; only
the roster (next week on) must be full and valid. He locks in the spot he holds that week. *Protected by:* integration
`test_the_week_under_way_keeps_its_spots`.

**2026-10-09 · Waivers: 2 days.** A drop is real once the player was drafted or locked into one of your weekly
lineups; a real drop puts him on waivers for 2 days (live: 48 hours; test league: 2 days of its clock). Nobody can
just add him — not even the team that dropped him. Claims (optional drop if it wins) settle when the 2 days are up:
the team lowest in the standings wins (worst record, then fewest points). Unclaimed → free agent. Add-then-drop before
any lock isn't a real drop: he's a free agent straight away (no waivers). Free agents are instant. **2026-10-27:** "any
lock" = any team's — a player locked into another team's lineup in a week since he joined you (traded for him: Harper
locked on nola's week 2, then dropped in week 2) is a real drop → waivers. *Protected by:* integration
`test_traded_player_locked_on_his_old_team_goes_to_waivers_when_dropped`.
*Protected by:* integration `test_real_drop_goes_to_waivers…`, `test_add_then_drop_before_any_lock…`.
**2026-10-27 · Claim order: resets each scoring period, winners go to the back** (replaces "lowest team always
wins"). At each period's first lock (5 min before its first game, whatever day that is; a 2-week playoff round resets
once) the order is reverse standings — worst record, then fewest points. Within the period, a team that wins a claim
goes to the back of the line (several winners: in the order they won). A claim is settled with the order at the moment
its waiver ended. *Protected by:* integration `test_a_claim_winner_goes_to_the_back_of_the_line`.
**2026-10-29 · The period's base order is frozen at its first lock.** "Reverse standings" = the standings as they were
at the period's first lock: only matchups from earlier weeks count, so a matchup that finishes mid-week (2026-10-25
rule) no longer reshuffles the order inside the period. Sorted like the Standings page (win %, ties = half, then points
for, then name), turned around. The Transaction Log's Waiver order tab shows that frozen record and PF. *Protected by:*
integration `test_claim_order_frozen_inside_a_period` (tests/integration/test_waiver_period.py).
**2026-10-27 · The Transaction Log: every move is kept, ghosts are hidden, one row per move.** Nothing is deleted
any more (the old rule took Hit and Run's Jarrett Allen waiver claim with it when Allen was dropped before locking in;
that claim and its undoing drop were put back by hand — the claim at its waiver's end, 12:27 AM Oct 27, the drop with
the Paul Reed add). Hidden (kept in the table): a free-agent add dropped again before he ever locked in, and that drop
(Kel'el Ware → Diabaté → Reed). A waiver claim always shows, and so does the drop that undid it. The player page and
the recap's pickups hide the same ghosts. A row = one checkout, and a drop on its own joins the same team's next
free-agent add-only checkout in the same week (UNO: Bridges dropped Oct 26 9:50 PM + McDaniels added Oct 27 = one row,
both times shown). Claims, trades and full swaps stay their own rows. *Protected by:* `tests/test_transaction_moves.py`, integration
`test_add_then_drop_before_any_lock…`.
**2026-10-26 · A claim that stops working is cancelled right away** — its drop player left the roster another way, or
the roster no longer has room — checked after every roster move and whenever claims are shown.
*Protected by:* integration `test_a_claim_whose_drop_player_leaves_is_cancelled`.

**2026-10-15 · Resetting the draft clears its recap and Autopick switches.** Draft Grades (and any week recaps) go with
the rosters; Autopick switches are reset. Draft queues and the draft order stay (2026-10-17: queues are kept so a reset
for someone running late doesn't wipe everyone's queue; briefly cleared 2026-10-15–17). *Checks: tests/integration/test_draft_reset_recap.py.*

**2026-10-15 · Chess-clock bidding.** A lot opens with the full bid clock; each bid adds the league's "Time added per
bid" (default 3 seconds) to what's left, never past the full clock (it used to restart in full on every bid). *Checks: tests/test_draft_clock.py.*

**2026-10-15 · End-of-draft nomination time.** Once no team still drafting has more than 25% of the starting budget left ($50 of $200), nominations use
the league's "End-of-draft nomination time" (default 15 seconds) instead of the normal one. *Checks:
tests/test_draft_clock.py.*

**2026-10-17 · Randomize order shuffles on screen.** Everyone watching the draft lobby sees ~7 seconds of the teams shuffling before they land in the new order (it plays once, only right after the commissioner presses Randomize).

**2026-10-09 · Every draft start has a warm-up (20 seconds since 2026-10-15; was 10).** The draft is on (everyone's pulled into the room) but no clock runs and no pick, nomination or bid counts until it ends; the page shows "The draft starts in 0:20"; an auction also shows a short Rec bid card (what it is, when it changes, what it doesn't do). *Checks: tests/integration/test_draft_warmup.py.*

**2026-10-09 · Draft room live updates.** The server pings every open draft room the moment the draft changes (a click or a clock running out) and each page reads its own copy; a slow poll stays as a backup (backend/fantasy_2026_27/live.py).

**2026-10-09 · When a draft clock runs out, the next starts 1 second later.** The page holds 0:00 for that second, then shows the new clock from its full time. Cosmetic: the clock that ran out isn't extended and nothing can be done in the gap.

**2026-10-09 · No adds, drops or claims until the draft is done** (Players page shows no buttons; the server refuses them).

**2026-10-10 · Bidding opens in draft order.** After a nomination, the next team in the draft order can bid right away, then each team after waits 0.25 s more (league setting "Bidding opens in order", 0–1 s, 0 = all at once). The head start rotates with the nominator. Bids also can't land before the lot opens. *Checks: tests/test_bid_opens.py.*

**2026-10-10 · Open pages reload themselves when a new version goes live** (checked every minute, when a tab comes back into view, and when the draft room reconnects after a restart; not while someone's typing).

**2026-10-09 · Auction bid bar: one button (the minimum raise), anything else typed** and refused outside minimum raise … most you can bid. No double raise, no All-in button.

**2026-10-31 · Recap: commissioner preview of the week under way.** From noon Central (6 PM until 2026-11-07) the Saturday before a week ends (a sim-date league: that Saturday) until its recap is ready, admins see a "Week N (Preview)" card and tab on Recap: the week's recap as if it ended now (`GET /admin/recap/preview/{week}`), never saved, never shown to anyone else. *Protected by:* `test_commissioner_preview_from_saturday` (tests/integration/test_recap_week.py).

**2026-10-30 · Draft Grades: Timing (auction only).** When the money went, from the frozen draft: the sales in four equal stretches (spent vs fair price); each team's spending in the first stretch, what it had left after it, and how it bought vs fair in the first stretch and after; "Should have waited" = top 8 buys where a later sale at the same position, projected at least as good, went for less (biggest saving per buy). Hindsight on prices, projections on value; shown, never graded. Computed on the page from the draft payload. *Protected by:* lint + build (frontend only, no new data).

**2026-10-10 · Draft Value (the recap's second draft tab, labeled "Drafting value based on the actual results of the 2026-27 NBA season"; the first is "Draft Grades", labeled "Draft grades based off the projected value"): actual points added, and a dropped player only counts while he was yours** (provisional; not built yet). Each pick: draft-day projection next to actual points added a week; color = actual − projected. A drafted player who's dropped (or, later, traded) credits the drafting team only through the week he left ("dropped Wk 4 · +2.1 a week, 4 weeks"); what he does afterwards counts for no one's draft (a pickup is a waiver move). "Biggest regret" callout = the dropped player who did most since — shown, never graded (2026-10-30: a ranked "Biggest regrets" list, top 8 dropped picks by points a week above the replacement player at his spot since he left — 2026-10-31: shown a week and ranked by that same number; dropped before Week 1 reads "before Wk 1"). **2026-10-30 · Live:** it counts every regular-season week that has started, the current week with its games so far (box scores land during games), and stops at the schedule's last regular-season week; no "through week N" label. **2026-11-08 · Replacement = a level, not a player:** each week's replacement score = the average of the next 12 best weekly scores at the position once every team's starters are taken: the 12 best G / F / C / TM, then the next 12 best players of any position for the Flex (commissioner) — the draft-day replacement player himself can be hurt (Brandon Ingram, F, hadn't played, so every forward's raw score read as "above replacement": Zion +41.3). *Protected by:* `test_draft_value_is_live`, `test_draft_value_replacement_is_a_level_not_one_player` (tests/integration/test_recap_week.py).

**2026-10-10 · Draft grades are in fantasy points — the only metric** (built 2026-10-11: `recap.py`, frozen the moment the draft completes; test leagues preview from their rosters. *Protected by:* `test_recap_draft.py`). Points added = a player's projected weekly MAX − the best player still free at his position after the draft (Jokić 45 vs 20 → +25 a week; 23 / 24 / 28 → +3 +4 +8 = +15); a team's is the plain sum of its starters'. The team list is "Team grades", never "Standings" (standings are real wins and losses). Price / pick is context only. The cell's color = points added − what that resource usually buys at that moment, also in points (auction: the money actually spent on the rest of the draft — not money that ended up unspent, which is its own ding — ÷ the points bought with it, on a curve — now 1.25 — so a big package can cost more per point, but more points always grades higher; snake: what that pick number normally gets — the Nth-best player by projection — so a better player falling to you is green (Wembanyama at 3 behind a Jokić / Wembanyama / Dončić ranking) and pick 1 can only be 0 or negative). Both drafts use the same yardstick: what that resource normally gets. Awards show the top 3 (#1 in full, #2–3 brief) and always lead with the player's value (points added a week); money or pick only explains it: Best buy (worth − paid; "paid $18 · worth $44"), Best buy under 10% of the budget (by value), Deepest bench (the team's two bench-spot players by value, shown by name), Biggest overpay (paid − worth; "$90 usually gets +10.3"), Worst drafted player (fewest points added; "vs J. Embiid"); snake: Best pick / Best late pick / Biggest reach ("R3·5 usually gets +1.5"). Roster cells: value, then "$84 vs fair $86" (auction) or vs pick (snake). The team table is "Draft Value (Projected)", no rank numbers. Unspent money is a separate ding. A 50-auction test found no curve clearly better than another (+0.41–0.48 agreement with projected standings).

**2026-10-23 · League activity (Home) shows the most important moves first** (replaces 2026-10-10's ranking). Only moves
that happened: a drop and the add it came with show as soon as they're made (2026-10-25: adds no longer wait for the player to lock in). A move is for the week it's
made in, or the next week once that week's rosters have locked (2026-10-24: Saturday's Jerome-for-Harden is week 2).
One entry per team per period (2026-10-25, restored — replaces the 2026-10-24 one-day bursts): every add / drop a team
makes between one week's roster lock and the next is one line; moves inside one period are linked. Players who came and went inside the week never appear. The box
fills by importance until the room runs out — the last one taken may run past the bottom, which fades it out — then
shows them newest first. A move's importance = its biggest
player's value **above replacement** through the move's week: value = the site's blend (25% preseason PROJ MAX + 75%
his weekly best over the 4 weeks ending with the move's week, once he has 4+ games there) — it moves with that week's
games and locks once the week is over; replacement = the 25th best value at his
role (G / F / C), or the 13th best NBA team; never below 0. Every entry halves each time a new week starts. Listed most
important first (the Home box shows as many as fit; Transaction Log has them all); top 15 kept; the draft is one entry
(its three biggest picks). The number is never shown. *Checks: tests/integration/test_activity.py.*
**2026-10-29 · A period is the matchup unit, not the week:** a 2-week playoff round (Championship) is one period, so
a team's moves in both legs are one entry, filed under the round's first week and named for the round (same as the
claim order's reset). *Protected by:* integration `test_home_activity_one_entry_per_period`
(tests/integration/test_waiver_period.py).

**2026-10-09 · Draft picks count as transactions** (they're entries in the Transaction Log).

**2026-10-09 · The draft pool only holds players / teams that fit at least one spot** under the league's roster
rules. *Protected by:* `test_pool_only_holds_entities_that_fit_a_spot`.

**2026-10-09 · Schedule: even round robins.** Set automatically, every team plays exactly once a week (odd leagues:
one bye a week, spread evenly); every pair meets about equally often. The commissioner can set any week by hand (League Settings → Matchups: a team × week grid of opponents, hand-set weeks underlined; click a week to edit it).
*Protected by:* `test_schedule.py`.

**2026-09-28 · Weekly lock:** rosters lock 5 minutes before each player's first game of the fantasy week.

**2026-09-28 · Trades:** no review, no veto. Deadline = the lock of the last regular-season week (confirm).

**2026-09-28 · Notifications:** in-site only, every category off by default.

**2026-10-11 · A 2-week playoff round is two legs:** each calendar week is its own week (its own lineup lock and best
game) and the round's score is the two legs added up — so the second week still matters. The All-Star break is the
opposite: two calendar weeks fused into ONE week (one best game). *Checks: tests/test_auto_playoffs.py.*

**2026-10-11 · Automatic playoffs (League Settings → Playoffs → Automatic, on by default):** fewer than 4 teams → a 1-week final; 4–6 → top 4 (Semifinals 1 week, Championship 2 weeks); 7+ → top 6 (Quarterfinals, Semifinals, Championship 2 weeks; top 2 seeds skip the first round). Counted from the teams in the league (none yet → the team limit). Off = set by hand. *Checks: tests/test_auto_playoffs.py.*

**2026-10-09 · IR.** IR spots are a league setting (0–3, default 1), extra on top of the roster (not drafted, never score). Only a player with a red or yellow dot (Out / Out For Season / Day-To-Day) can move there, and only after a confirm pop-up. Moving in locks him on IR for the 4 weeks after the current one (before the season: through Week 4): no moves, no drop. **2026-10-11:** once his last IR week is under way, he can be moved (or dropped) for the next week — e.g. IR in Week 1 → frozen through Week 5; during Week 5, looking at Week 6, he's free for Week 6, and Week 5 stays IR in the history. **2026-11-25:** looking further ahead never frees him sooner — until his last IR week is under way, a move made viewing any later week is refused, as mover or swap partner (Cody, during Week 6, viewed Week 8 and pulled Brandon Miller — IR through Week 7 — out of IR for Week 7; left as is, unfixable). *Check: `test_ir.py::test_looking_past_his_ir_weeks_doesnt_free_him_early`.* **2026-10-27 · IR = 4 weeks from the first week he can still be put there** (Banchero): moved before his lock this
week → this week + the next 3 (week 2 → weeks 2–5); after it → the next 4 (3–6). Service Time shows the IR weeks the
moment he moves, before each one locks. Banchero (moved before his week 2 lock under the old count) corrected 6 → 5;
the other IR players were already right (preseason → 1–4; Duren, Missi after their week 1 lock → 2–5). Commissioner
fix: `POST /fantasy/2026_27/admin/ir/{player}/through/{week}`. After his IR weeks, a player still on IR when his week locks is locked there for that week like any spot (lock record; no move for that week). *Checks: tests/integration/test_ir.py.* **Trades (2026-12-17, commissioner): a player on IR can't be traded** — see Trades. *IR count and Service Time: `test_ir.py::test_ir_after_this_weeks_lock_is_the_next_4_weeks`, `::test_service_time_shows_ir_weeks_right_away`, `::test_after_ir_ends_staying_on_ir_locks_like_any_spot`.*

**2026-10-09 · Players traded mid-season showing their old NBA team until they play for the new one is fine.**
**2026-12-13 · Replaced:** he's on his new team as soon as a box score lists him for it, minutes or not (inactive and
two-way listings count) — commissioner, after Mann sat on BKN while listed for NOP. *Checks:*
`test_traded_player_week.py::test_listed_for_a_new_team_without_playing_moves_him`.

**2026-10-11 · Devices (Account page): every login is listed and can be logged out.** The device name comes from the page itself (an iPhone or iPad in desktop mode claims to be a Mac, and Firefox / Chrome on iOS claim to be Safari). Each login is a server-side record (device from the browser, Discord or phone code, when, last active); the cookie points at it, so "Log out" on a device ends it on that device's next request (checked at most a minute late). "Log out everywhere else" keeps this one. Logins from before 2026-10-11 aren't listed but still expire on their own date. *Checks: tests/integration/test_devices.py.*

**2026-10-11 · Log in on your phone: a QR code from a logged-in computer** (account menu → "Log in on your phone"). The code is a one-time link (10 minutes, one use); it opens a confirm page and is only spent when you press Log in, so link previews and scanners can't burn it. Same session as Discord login. No Discord bot or server (the commissioner has none; bots can only DM people in a shared server). Logins last ~10.5 months (320 days). *Checks: tests/integration/test_phone_login_links.py (once, expiry, logged-in only).*

**2026-10-09 · No commissioner "are you sure" safeguards** (e.g. nominating for whoever's up). Instead: a list of
features to hide / strip back / lock behind higher permission levels.

**2026-11-08 · Pickups: a Roster section only winless teams see** (rebuilt the same evening: the first version ranked by
the week projection and suggested absurd drops — rejected). A team with no wins or ties after 3+ weeks gets a collapsed
Pickups card under its roster (owner and commissioner). Real games only: level = FP per game this season (under 8 games,
blended with last season worth 10 games), replacement = 5th-best healthy free agent at the position (3rd-best free NBA
team), week score = level + 1.5 per game over 3 + 0.7 per soft game (top-10 FP allowed) + half the minutes change.
Start: a healthy bench player beats a starter by 2.5+. Add: a free agent who'd count this week (waiver ends before his
first game), healthy, beats the weakest starter he can replace by 2.5+; one add per starter replaced; NBA teams included
(one row at most). Depth: one healthy player at G / F / C while another position has 3+ → a backup at the thin one
(a waiver claim may count from next week), dropping the crowded position's weakest bench player, never one better than
the backup. Drop, carefully: only within 1.5 of replacement (an injured good player never), never the last healthy G / F /
C; no safe drop → no add. Each move shows both players with labeled AVG / MAX (the Players page's) and short facts:
games, soft opponents, minutes change, teammates out; no other numbers. Nothing to suggest → "No recommendations for
Week N". *Protected by:* `tests/test_pickups.py`, integration `test_pickups_only_for_winless_teams`,
`test_pickups_runs_for_a_winless_team`, `test_pickups_with_injuries_and_text_dates`.

## Scoring

**Scoring rules are data** (`scoring.py`; per league). A player's week = his best game; an NBA team's week = its best
game (both "best_game" today). *Protected by:* `test_scoring.py` (recomputes 10 player + 3 team games from the current
rules — change the rules and the checks follow).

**2026-10-08 · Clutch: +2 per clutch point** (3 total for a clutch point, with the point itself).
**2026-10-26 · Clutch is decided before the play starts:** last 5:00 of the 4th / OT and within 5 on the score before
the shot (a 2 that cuts 7 to 5 isn't clutch). Same as nba.com's clutch stats (210 of 210 players, Oct 23–25).
*Protected by:* `tests/test_live_clutch.py::test_clutch_points_use_the_score_before_the_play`.
**2026-10-26 · A stat correction to a finished week:** re-run the overnight job for its dates, then
`POST /fantasy/2026_27/admin/week/{week}/restat` — the one way to rebuild a frozen weekly recap and refill the projection
check's actuals (returns the old recap). The saved pre-week projections stay as they were. Week 1 restatted for the
clutch recount (no result changed). *Protected by:* `test_recap_week.py::test_restat_rebuilds_a_frozen_week`.

**2026-11-08 · Weekly recap: "Best free agents (no clutch edition)"** beside Best free agents. Same rule (nobody's
at week's end, beat at least one starter, best 4), but every game is scored without the clutch bonus. Frozen weeks get
it only through restat. *Protected by:* `test_recap_week.py::test_week_report_after_the_week_ends`.

**2026-10-27 · The live pull keeps a finished game for 30 minutes** (was 15), and the live loop stays awake for it even
when it was the night's last game. The NBA's scorers entered Mobley's overtime stats (CLE–MIN, Oct 26) up to 36 minutes
after the buzzer; the 15-minute stop froze him at 29.5 (real 41.5) until the 4 AM nightly.
*Protected by:* `tests/test_live_clutch.py::test_a_final_game_is_pulled_for_30_minutes`.

**2026-10-09 · NBA teams, points allowed: +1 per point under 125, only down to 100 (at most +25), then +5 under 100.**
TEAM draft 7 bonuses (commissioner's cutoffs 2026-10-08): fast break ≤12, paint ≤40, 15+ turnovers forced, glass +10.

**2026-10-11 · NBA team bonuses worth more the rarer they are:** 15+ turnovers +2 (48% of games), fast break ≤12 +3
(37%), paint ≤40 +4 (21%), glass +10 +5 (10%). Projections rebuilt (OKC PROJ MAX 33.6 → 35.9; order unchanged).

**When scoring rules change, rebuild:** player + team projections and team curves (`scripts/build_projections.py --post`),
then '23–'26 history (`POST /admin/history/build`); `scripts/check_site.py` flags anything missed.
*Protected by:* `test_version_stamp_follows_the_rules` + the check-up (GET /admin/health).

## Win probability

**2026-10-10 · Showing a chance (win %, 1+ Game %): the two sides always pair up.** Exact 0 / 100 → "0%" / "100%"; above 0 but under 1% → "<1%" with the other side ">99%"; otherwise whole numbers adding to exactly 100 (never 99 or 101). A 0.9% chance never reads 0% or 1%. One helper: `winText` in frontend/src/components/fantasy/teamWeeks.js.


**2026-10-09 · Simulated, back-tested.** The rest of the week is played out thousands of times: each starter keeps his
best game so far, plays each remaining game with his chance to play (0 if the injury report has him out, else his
share of his team's last 20 games), each game drawn from his own game scores. NBA-team spots likewise. Opponent
strength and week-to-week form were tested and left out (no gain). Back-test on 2025-26: average miss 0.078 vs the old
projected-gap method's 0.145 (`WINPROB.md`, `scripts/backtest_winprob.py`).
*Protected by:* `test_winprob.py` (0–100%, sides add to 100%, decided weeks exact, can't-catch-up = 0, more lead / games
never hurt, out games count for nothing, identical teams ≈ 50%, calibrated on made-up weeks).

**2026-11-08 · A game in progress is still uncertain.** A live game is one more game in the week, not a sure number:
its projected end (points so far + his average over the minutes left) with his full-game spread × √(share of his
usual minutes left), so the swing shrinks to 0 at the buzzer. The week = best of (his best finished game, tonight,
games still to come), and its variance feeds the win chance — before this a matchup read 0% at halftime while Flagg
could still add 16 to a 31.5. NBA teams in the 4th likewise (spread × √(share of regulation left)). No extra live-bar drawing on Matchup (removed 2026-11-08 — not asked for).
*Protected by:* `tests/test_live_projection.py`.

**2026-10-25 · Weekly recap: when it's made, and its awards.** Made (and frozen) once every NBA game of the week is final
— Best free agents needs all of them — or at 2 AM Central the Monday after if a game still isn't marked final. Pickup of
the week = adds that locked into the week, each linked to what it replaced: a drop by the same team in the same period
(lock to lock, same kind), else that team's latest drop of the same kind from the week before with no add in between
(2026-11-15: nola dropped Dosunmu Sat Nov 7, added Garland Mon Nov 9), else the player that team moved to IR that week (2026-11-15: not one already on IR the week
before — Garland read as replacing Butler, stashed since the draft); else, for a pickup who started, the starter of his kind he pushed to the bench (started for that team the week before, on its bench this week; 2026-11-29: Mits dropped Davion Mitchell for the Grizzlies, who took OKC's team spot — read as an open spot; a player can't play the team spot, so it's Grizzlies vs OKC, shown "to bench"; *check:* `test_recap_week.py::test_pickup_that_benched_a_starter_is_measured_against_him`); else an open spot — only if the team had an empty roster spot (IR aside) the week before (2026-11-29, commissioner; with a full roster he replaced the drop he came with, any kind, else the team's latest unpaired drop, else he's left out; *check:* `test_no_open_spot_without_an_empty_roster_spot_the_week_before`) — shown with no one replaced and
his own points as the gain (2026-11-15, was left out); the pickup must outscore who he replaced; top 3, pickups who started first, then by points gained. Left on the bench shows the top 3 — each team's one biggest swap (any bench player over a starter whose spot he fits), its number = that swap's difference (2026-11-08: it showed the whole best-lineup gap, so Daniels 33.0 over LeBron 21.0 read −13.0). *Checks:* `test_recap_week.py::test_bench_card_number_is_its_own_swap`.
Versus projection rows show each day's points (best in orange, a missed team game OUT) and where the week ranks among
his own weekly scores (last two seasons + this one). Look: see the 2026-10-25 preview (team cards with plates + names,
faded emoji, shared bench / pickup rows). *Checks: tests/integration (recap).*

**2026-10-11 · Weekly recap (built):** a tab per finished regular week, frozen when first built. Best / worst team,
biggest / closest win, players of the week (best starter at G / F / C / TM; a flex starter competes at his own position),
best free agents (top 4, only if they beat a starter), versus projection (frozen weekly projection scaled by games
played), optional awards only when they qualify — Improbable win (2026-11-01: Mon–Sat chances only — Sunday's comeback is the Buzzer Beater; winner under 50% by 0.05+ in all; ranked by 0.5 − chance summed, so days as the favorite count against — each day weighted 7 ÷ days left in the week (2026-11-08: Monday ×1 … Saturday ×3.5, a low chance late is far more improbable; the weighted sum must come out behind, so a Monday underdog who was the favorite late doesn't qualify); the Buzzer Beater's matchup is skipped, one comeback award per matchup; `recap.IMP_AREA`), Buzzer Beater
(behind after Saturday, won Sunday, no starter whose only game was Sunday), Left on the bench (one team), Pickup of the
week (an add that beat the player he replaced) (2026-11-01: the drop he replaced = the one in his own move; else a drop no other add's move made — same period first, else the latest before him) — then standings with games behind over the last 5 weeks (2026-12-13, was 8: nine x-axis labels collided by week 8; frozen reports keep 8 stored, the page shows the last 5). `recap.py`.
*Protected by:* `test_recap_week.py`.

**2026-11-01 · Standings order and averages.** Standings rank by win % (a tie = half a win); tiebreakers, in order:
head-to-head among the tied teams (only when every one has played every other), points scored per matchup, fewest
points allowed per matchup, payment order (earlier first, the commissioner last; stored as `fantasy_teams.joined_at`,
set with POST /admin/league/joined — 2026-11-01 from the Winnings paid list, Hit and Run moved last; new teams go
after everyone). The same on the server
(`engine.rank`: playoff seeds, waiver order) and the pages (`standings.js`); stated on the Rules page. (Ranking by games behind first was tried the same day and reverted by the commissioner.) GB is measured from the best
W-L in the league. Home's card and the Standings page show points for / against as averages per week (PF/wk, PA/wk,
Diff/wk), not totals; Home's card adds GB. The Standings page opens on the latest counted view — the week under way, "Week N (so far)", once one of its matchups is done — so it shows the same records as Home's card. *Protected by:* `tests/test_standings_rank.py`.

**2026-11-01 · Recap speed.** The live league's Draft Value is saved in the database after the nightly box scores
(4 AM Central, `recap.nightly_save`) and the Recap tab only reads it — it counts games through last night. The
commissioner's preview (and test leagues' Draft Value) are kept 5 minutes and rebuilt in the background
(`recap.kept`); a finished week is frozen as before. Improbable win's card: who + low point on top,
the chart full width under them, day labels as page text. *Protected by:* `test_recap_week.py::test_draft_value_saved_not_built_on_a_visit`.

**2026-11-07 · A week's "before" chance is the one at lock-in.** On a week's first day the win-chance snapshot is
taken 5 minutes before the day's first tip (the first lock: lineups set, the day's injury news in), not at 3 AM — Deco
read 9% at 3 AM Monday off lineups nobody had set yet. The other days keep the 3 AM snapshot; sim-date leagues are
unchanged. A rebuilt first day uses the injury report as of that lock-in. `snapshots.waits_for_lock`,
`scheduler.lock_winprob`. *Protected by:* `tests/test_winprob_lock_in.py`.

**2026-11-01 · Win-chance snapshots belong to the calendar week.** The daily snapshot is the chance for the matchup of
the week that day is in, never next week's (a team's own view opens next week once its starters lock, which had filed
Thu–Sun snapshots under the following week). Improbable win reads only the week's own days. Missed days are rebuilt
(POST /admin/winprob/rebuild): the clock set to the night before, the injury report as of 3 AM Central that day (the
log undone back to then; before its 2026-10-30 start, the earliest report it can rebuild), the week's lineups; nothing
else changes. *Protected by:* `test_recap_snapshots.py::test_winprob_filed_under_the_calendar_week`,
`::test_rebuild_a_missed_day_leaves_everything_as_it_was`.

**2026-10-11 · Recap snapshots are saved, not rebuilt:** each matchup's win probability before every day's games
(3 AM job, plus on boot; first snapshot of a day kept, none once the day's first game tips) and each week's projections,
frozen when the week starts: per-game mean = preseason PROJ AVG blended with the season so far by games played (the
one rule, "Weekly projections" 2026-10-18), scaled at recap time by games actually played (0 games → 0). `snapshots.py`.
*Protected by:* `test_recap_snapshots.py` (unit + integration).

**2026-10-11 · Free-agent advisor (designed, not built):** two levels — better player (rest of season: streak-aware
level × availability; an injured star keeps his level, never a drop) and better this week (expected best game with next
week's games, +2 or more). Shown only to teams at least 3.5 games behind the leader. Lives on the Roster page (redesign
first). Study: PROJECTIONS.md "Free-agent study".

## Weekly projections

**2026-11-30 · Chance of playing 1+ game this week: fitted on what happened** (commissioner: "if we're underhitting").
Saved Weeks 1–6: said 30–70% played 11–39%; said 98%+ missed the whole week 1 in 11 — games were treated as
independent coin flips. Now the week's 1+ chance = a logistic fit on '24–'26 box scores of every pool player-week (his
share of his team's last 20 games, the run of games he's missed going in, his games this week; `lineup.week_play_chance`,
coefficients in `PLAY_FIT`); each game keeps its own chance, and the week is set to that number — lower = a whole-week-
out chance (mixed into the weekly number at his floor), higher = each game's chance raised alike. On the injury report
with no real miss yet, the report math stands (its saved numbers were on target: said 80–95%, played ~85%). Check on
'27 (never fit): every band within ~5 points (said 97% → played 98%, 60% → 58%, 40% → 33%). From Week 7 on.
*Protected by:* `test_week_projection.py::test_week_play_chance_from_box_scores`, `::test_on_the_injury_report_is_never_a_sure_thing`.

**2026-11-30 · From Week 7 on: prior + last 4 finished weeks, clutch split out** (commissioner; replaces the 25/75 rule
below for Week 7 and later — Weeks 1–6 and everything already saved, Week 7's frozen recap copy and projection-check
row included, stay as they were; preseason projections themselves unchanged). A week is finished at Monday 12:00 am;
only finished weeks count. One game's number = **70% prior + 30% his average over the last 4 finished weeks** (no games
there = the prior), prior = (10 × his preseason PROJ AVG minus its clutch + his points this season) ÷ (10 + his games),
all **clutch-free** (clutch is noise); then **+ expected clutch** = −0.0667 + 0.0278 × PTS/G + 0.1144 × clutch PTS/G this
season + 0.2558 × clutch PTS/G over the 3 seasons before (under 3 games = the 3-season number), scored by the rules.
NBA teams: the same blend, no clutch. His swing, the opponent factors, best-of-the-week and chance of playing are
unchanged. Why: backtest '24–'27 (PROJECTIONS.md "Weekly blend backtest"): best-game miss 6.94 → 6.60 on the held-out
seasons, better in every tier / position / minutes / archetype view, no lean. Used by the week total, the number under
each game, the projection check and the recap's frozen week (`projections.blend_v2`). Same day: the player page header (weight on
his own numbers = 30% if he played in the last 4 finished weeks + 70% × games ÷ (10 + games)) and the transaction log's
values (weekly units: prior = 3 weeks of PROJ MAX + his weekly bests, 70/30 with the last 4 finished weeks through the
move's week; moves in Weeks 1–6 keep 25/75; clutch stays in both, their numbers can't be split) switched too. *Protected by:* `tests/integration/test_week_projection.py::test_v2_from_week_7_finished_weeks_and_clutch_split_out`, `::test_v2_rule`.

**2026-10-20 · Set in stone: projections blend the preseason with his last 4 weeks** (replaces the 2026-10-18 games-
played rule, 1/14 a game, and the calendar rule before it). Once he's played at least 4 games in the last 4 weeks (this
week and the 3 before), his per-game number = 25% preseason PROJ AVG + 75% his average over those 4 weeks — a moving
window. Fewer than 4 games there (hurt, just signed) = preseason. A week's projection = the expected best game across
the games his team has left, each at that number × the game's factor, his swing (**since 2026-10-27: his own spread
over his games in the last 20 weeks** — this season's weeks so far, the rest from the end of last season — no preseason
blend; under 10 games there = the preseason model's swing. Was model + his 4-week spread: Edwards' first 4 games, one a
34-point clutch night, read as a 0.65 spread and projected 79.6 off a 79; stars beat 2.1× their average in ~1% of games
over 3 seasons, nearly all big clutch nights; *protected by* `tests/test_game_spread.py`), his chance of playing each,
never below his best this week. One rule (`projections.blend` /
`season_weight` / `game_cv`) for the week total, the number under each game, NBA teams, the recap's frozen weekly
projection and the player page header. (Opponent ratings keep their own ramp: league average → own games, 1/14 a game.)
*Protected by:* `tests/integration/test_week_projection.py`, `tests/test_recap_snapshots.py`.

**2026-10-18 · Each game's number knows the opponent.** One game's number = his per-game projection (above) × a factor
for that game: opponent's defensive rating, pace and net rating (from box scores; every team starts at the league
average and moves onto its own games, 1/14 per game it has played, last season not used), home/away and the opponent
playing yesterday (from the schedule, full effect from day 1). Sizes from the backtest (PROJECTIONS.md): +0.89% per
point of opponent defensive rating, +0.87% per possession of pace, −0.23% per point of net rating, home +3.0% vs away,
opponent on a back-to-back +2.2%. The week total is the expected best across each remaining game's own number (not
their average: a 27.1 and a 28.1 beat two 27.6s), with the model's game-to-game spread and his chance of playing each
(`projections.week_best`); the win-probability sim uses the same per-game numbers.
**Availability in a week (2026-10-18): misses stack only for an injury.** One rule (`lineup._chances`) for the weekly
number, 1+ Game % and the win chance. Healthy (played his team's last game, not on the report): each game independently
at his own per-game chance from his scattered misses (availability_patterns, 2026-10-12: Haliburton 96%, Kawhi ~90%),
no "whole week out" chance — the season model's stretch share stays in season value (PROJ MAX ranking, bid guide).
Missed his team's last games: the miss-streak chances. ESPN Out: 0. Week = Σ chance of playing k games × expected best
of those k. Players
only (NBA teams stay 1.0). `opponent.py`. *Protected by:* `test_week_projection.py::test_game_factors`.
**On the injury report is never a sure thing (2026-10-26).** Week 1 check: Knueppel, Lively, Porter Jr. read 100% and
never played (no games yet = no miss streak, and ESPN's return date was taken as certain). Out → his games after ESPN's
estimated return count as first games back after a run of misses (at least 2, plus each game he's out this week);
Day-To-Day → his next game is one after a miss. Healthy players unchanged. *Protected by:*
`test_week_projection.py::test_on_the_injury_report_is_never_a_sure_thing`.
**Rest isn't an injury (2026-11-02).** Siakam and George, Out – Rest on Monday, read ~40% a game for the rest of the
week. A Rest listing (and the night off it caused) leaves his usual per-game chance; a longer run of misses before it
still counts. 2021-22 official reports: 11 of 12 Rest listings played their next game. *Protected by:*
`test_week_projection.py::test_rest_is_not_an_injury`.
**Out: short vs long (2026-11-03).** With an ESPN return date, his first game back follows the games he's already
missed plus every game ESPN has him out before that date (this week or later): one game out → 48%, two → 36%, three →
31%, six+ → 15% (the miss-streak chances). Replaces the flat "at least two misses" for every Out, which read a one-game
absence like a three-game one. No return date: unchanged. *Protected by:* `test_week_projection.py::test_out_short_vs_long`.
**Missed games: no made-up misses, short absences hit one game (2026-11-03).** Siakam (one day off, two games left,
a ~29 week) showed 15: every Out counted at least two misses, the miss-streak chances (all misses pooled, mostly long
injuries) applied to every game, and game 2 assumed he'd missed game 1 too — 41% to play neither. Now: the run is only
games he really missed plus those ESPN has him out before his return date. A short absence (run ≤ 2, Day-To-Day
included): only his next game takes the miss-streak chance; every later game is his usual chance (one game out, two
left: 26.5 vs 28.8 healthy). A long one (3+): the chances keep falling while he keeps missing. *Protected by:*
`test_week_projection.py::test_on_the_injury_report_is_never_a_sure_thing`, `::test_one_missed_game_costs_about_one_game_of_max`.
**After a game back, the next is his usual chance (2026-11-03).** Coming off misses, each game's chance depends on
whether he played the one before: after a miss, the next miss-streak step; after a game played, his usual q. (Before,
game 2 always took the "missed game 1 too" chance, so his best-game week sank even when he was likely to play.) The
chance of zero games is unchanged. *Protected by:* `test_week_projection.py::test_after_a_game_back_the_next_is_his_usual_chance`.

**1+ Game % = chance of a HEALTHY game (2026-10-26).** Jaren Jackson Jr. (10 min) and Markkanen (6 min) left Monday's
game hurt and read 100%. A game counts once he plays 40%+ of his usual minutes (median: this season once he has 3+ games, else this season and last); a shorter
one is "cut short" — only for players who usually play 20+ minutes (the measured group; a bench player's short night is
garbage time). Measured ('21–'25, `scripts/projection_study/injury_exit.py`): 2% of played games are cut short,
worth ~11% of his average; after one he plays his team's next 1 / 2 / 3 games 59 / 64 / 65% (vs 94 / 92 / 90%). So
every game left carries the 2% cut-short chance, and coming off a short game (not already on the report) the next games
use × 0.63 / 0.70 / 0.72. The weekly projection uses the same per-game chances; the projection check scores 1+ Game %
against healthy games played. *Protected by:* `test_play_prob.py::test_a_game_cut_short_isnt_a_healthy_game`,
`test_doomsday_played_once_left_hurt`.

**2026-12-05 · The win chance reads each week's real shape, not a bell curve.** A week still to play is a floor (the best
game so far) plus a long upper tail, so each starter hands over 100 quantiles of his week (`projections.week_dist`
out_q, or the NBA team's own draws) and the matchup is played out from them (4,000 runs, fixed seed); a starter without
them keeps the normal curve. Commissioner: Rockets needing 38+ in their last game read 0.7% — "entirely plausible and
NOT < 1%". *Protected by:* `tests/test_winprob_shape.py`.

**2026-12-05 · An NBA team's game = its 7 scoring stats drawn together, scored by the rules** (commissioner; replaces
the bell curve on the team's game scores, and the preseason curves built by resampling 2025-26 game scores). The cause
of the too-low tail: the spread treated the scoring parts as independent. `team_game.py`: points scored and allowed,
fast-break and paint points allowed, turnovers and shot clock violations forced, defensive rebound margin, drawn with
their real correlation (normal scores of each stat around its team-season average, every regular-season team-game
2017-18 → 2025-26; fast-break pairs 2021-26, the only official team fast-break numbers) and each stat's real swing (a
table over normal scores, so skew and tails are the real ones); shot clock violations a Poisson count at the team's rate
(variance = mean in the data); paint points in 2s; counts whole and never below 0. Each draw is scored by the league's
rules — the thresholds make the shape; no game totals are resampled. Built by `scripts/team_game_shape/` into
`team_game_shape.json`.
- Centre (`lineup.team_game_dist`): each stat's average = prior worth `TEAM_PRIOR_GAMES` (20) games + this season's
  games. Prior = the league's level this season (once `TEAM_LEAGUE_NOW` = 200 team-games are in; the lines are
  absolute and scoring moves season to season) + how far the team was from its league in its last 2 seasons (recent
  double, plus a league-average season).
- Spread: each stat's swing = the league's, worth `TEAM_SPREAD_GAMES` (60) games, + the team's own swing this season.
- Every path: the week projection and win chance (best of the games left, never below the best finished game; sum
  leagues add them), a game in progress (its stats so far + the rest of the game drawn the same way, swings × √share
  left — before and in the 4th), the per-game number shown under each game, the weekly projection log, and the
  preseason PROJ MAX / MAX low / high (`apply_team_schedule`: the same draws, points allowed moved so the average game
  is the stored roster-defense PROJ AVG; the curve changes only when the team pool is reloaded, its weeks follow the
  schedule after every injury pull — 2026-12-07).
- Anchor (team-seasons centred on their own averages): 2017-26 real vs model 30+ 21.7% / 21.8%, 35+ 13.2 / 13.2,
  38.5+ 6.7 / 6.5, 42+ 2.4 / 2.2; components independent: 38.5+ 3.2%.
*Protected by:* `tests/test_team_game.py` (2021-26 shares vs real, independent misses, never negative, scorer = rules,
a game at the buzzer = its score).

**2026-10-19 · The win chance is a formula on the projections** (replaces the simulation). Margin = team A's projected
total − team B's (the numbers shown); spread = √(sum of every starter's variance), each from the same per-game numbers,
chances and spread as his projected week (`projections.week_dist`); chance = normal curve. It can't disagree with the
totals, and it's instant. Served from the last build (a minute; a roster change rebuilds at once).
*Protected by:* `tests/test_winprob_formula.py`, `tests/integration/test_winprob_served.py`.

**2026-10-18 · One source per projected number (site audit).** League activity values a player at the PROJ MAX the
site shows (`shown_max`), not the raw season column. The pop-up's Projected tab shows the draft list's numbers (board:
MAX, FLOOR, CEILING, games) instead of recomputing them in the browser. The player page's weekly-bests chart plays
each game at his per-game chance (scattered misses), the same definition as the shown MAX. The recap's frozen weekly
projection uses the weekly number's spread (`projections.game_cv`). *Protected by:* `data_audit.py` (pop-up vs draft
list), `test_week_projection.py`.

**2026-10-19 · Projection check.** Every pool player's and NBA team's weekly projection, 1+ Game % and per-game number
are saved on the server before the week's first game (3 AM job and every restart; never once a game has started), and
filled in with what happened once the week is over (`projection_log.py`, page /projection-check: average miss, how
wide misses ran against what the projections said, 1+ Game % against who played). *Protected by:*
`test_projection_log.py`.

**2026-10-19 · Injury weeks follow the current report.** After every injury pull the per-week projections are rebuilt:
weeks ending before an Out player's return date are 0, and his return week counts only the games from that date on.
**2026-12-13 · Only from today on:** a current injury takes out only his games from today until the return date; games
before today count as usual (past weeks keep their projection). It had zeroed every week before the return date,
played ones included, so the pop-up's week strip showed each played week as "Out" in red. *Protected by:*
`test_week_projection.py::test_return_week_counts_only_games_after_the_return_date`.
**2026-12-07 · NBA teams too:** the same pull rebuilds each NBA team's weeks (games, projection, PROJ MAX / MAX low /
high) from its stored curve on the schedule and league weeks as they stand (`projections.reapply_team_schedule`). They
had stayed as loaded preseason: the Cup's 2 unscheduled games were both guessed into Dec 7–13 (Hawks card 3 games vs
the real 2 — one landed Dec 4) and the Championship was one 7-game week instead of 2 legs.
*Protected by:* `test_week_projection.py::test_return_week_counts_only_games_after_the_return_date`,
`tests/test_team_game.py::test_team_weeks_follow_the_schedule`.

**2026-12-07 · Injury feed backups.** ESPN refused our server with 403 on every injury sync from Dec 2 (the list sat
frozen; it still answers the Mac). Two backups: the server tries ESPN's second host (site.web.api.espn.com) after the
first, and the Mac relays the feed (`scripts/injury_relay.py`, launchd every 15 min while awake, skipped when the
site's list synced in the last 30 min) to `POST /nba/admin/injuries/push`, synced under the same rules — an empty feed
never wipes the list. *Protected by:* `tests/test_injury_backup.py`.

**2026-10-19 · One lock countdown.** Home, Roster and Players show the same LockClock from one lock time
(`lineup.first_lock`: 5 min before the week's first game).

**2026-10-21 · Draft Grades are frozen at draft day.** Their projections are the ones saved when the grades were built
after the draft; later injury updates move the draft list's PROJ MAX but never the grades. (`data_audit.py` no longer
compares the two.)

## Mid-Season Report

**2026-11-16 · Live numbers where they're simple, nightly where they're finicky.** Commissioner-only, through week 9
at most. While NBA games are on (a tip-off in the last 4 hours) it rebuilds every 10 minutes from fresh numbers: the MVP
groups, Most improved, Top rookie, Sixth man, Biggest game, Best game on the bench, Same lineup, Revolving door,
One-man team, Just for fun, All-Fantasy. These 8 refresh nightly (4 AM): Steadiest player, Most up-and-down,
Unluckiest, Stuck with the draft, Best pickup, Healthiest roster, Most games missed, Most balanced (run.py
NIGHTLY_CARDS). *Protected by:* none.

**2026-11-17 · Awards are totals; All-Fantasy is per week; 7-of-9 cutoff.** Awards (MVP groups, Most improved, Top
rookie, Sixth man) rank totals. Most improved = biggest total gain this season vs last over the same week numbers, among
players who produced (a best game above 0) in 7 of every 9 of those weeks (rounded up; 4 of 5) in BOTH seasons and whose
season total is above replacement in BOTH (Draft Value rule on totals; last season's from the same week numbers).
All-Fantasy = best average week, only players and teams who played 7 of every 9 weeks (rounded up). *Protected by:* none.

**2026-11-23 · Most balanced / One-man team skip a team's week with no starter above 0.** The top starter's share of
a week's starter points needs points to share: a week that has only just started (every starter at 0) is left out of
that team's average, as is a week whose total is at or below 0. The zero total crashed the whole build on a week's
first day. pipeline/extra.py. *Protected by:* none.

**2026-12-17 · Unluckiest measures each starter against his saved pre-week projection.** A loss is bad luck when the
starters' saved pre-week projections (the projection check, frozen before the games) had the team winning; own luck /
opp luck on the card = actual − projection. Was each starter's median weekly best over the last 2 seasons + this one,
which ignored how many games he had (a week's score is his best game: 2-game weeks run under the median, 4-game weeks
over) and called Unethical's week 8 a +40 favorite when the projection had it 149–148. Same ranking (bad-luck losses,
then swing): Unethical 6 → 3, CodyDone 1 → 3, Notretower 3 → 1. pipeline/luck.py, run.py. *Protected by:* none (the
luck step prints how many starter-weeks had no saved projection).

**2026-12-17 · Healthiest roster / Most games missed show points lost, and the monitors draw it.** Teams still rank
by games missed (ties: points lost). The second number is labeled **Est. Points Lost** (commissioner's words), whole points in red with no
minus ("MAX lost" with decimals read as confusing), in Chakra Petch (simple, squared) with a red glow like the monitor's red line; games missed stays in the
card's own Bricolage, so the two read apart without fancy faces (Orbitron / Knewave rejected 2026-12-17): a week he missed entirely costs his normal week, a partly missed week the share missing
those games costs. Normal week (changed 2026-12-17, commissioner: "he played < 2 games, are we really using his actuals
alone w/o a projection weight"): his PROJ MAX (the draft list's number, players/board) counted as 3 healthy weeks (the
site's 10-game prior), averaged with his actual weekly MAX in each healthy week. Duren (3 games all season) went from
a 21 normal week / 152 lost to 36 / 261; Curry (two healthy weeks, 77 and 55) from 66 / 231 to 49 / 170. Players on the card are ordered by points
lost. Each heart monitor pulses green at his weekly MAX; a week he missed any game adds a red beat as tall as the points
that week lost, so a week out (red flatline + full-size red beat) outweighs a game missed here and there (a small red
blip), as asked on 2026-11-15. redesign/sup_health.py, health_value.py. *Protected by:* none.

**2026-11-23 · No scroll bar of its own inside Recaps.** The report's frame is as tall as the report and never scrolls;
only the page scrolls (a bar coming and going in the frame resized the cards and jiggled the page). Recap.jsx
`MidSeason`. *Protected by:* none.

## The draft record

**2026-10-17 · The draft is kept for good.** Every pick is written to a permanent record (fantasy_draft_picks) when it's
made; drops and trades never touch it (they used to delete the roster row that carried the pick). Draft results and
Draft Grades read from it. The three picks lost to drops on draft night were restored from a copy saved during the
draft. *Checks: tests/integration/test_draft_reset_recap.py.*

## Trades

**2026-10-17 · Trades go through the Trades page only, and the commissioner approves them.** A team proposes (players
out, players in, its own drops); the other team accepts (with its drops) or declines; the proposer can cancel. Both
rosters must end up legal (same rule as add/drop checkout) when sent, when accepted and again when the commissioner
approves; nothing moves until approval. Everyone sees every trade. Logged as adds / drops "via trade". A trade's drops happen only on approval. A player on IR can't be traded (2026-12-17, commissioner: "simplest to block trading anyone who's on IR"; was: tradeable once his IR weeks were up — a trade can't seat anyone on IR, so a team sending its IR player had to drop someone while its IR spot sat empty); in the builder his row can't be picked. A drop in a trade follows the drop rule (not while locked on IR). The proposer never picks the other team's drops: a 2-for-1 can be sent, and the other team can't accept until its own roster after the trade is legal — its drops, picked by it (2026-12-17, commissioner: "before they accept THEY must determine their legal roster"). Counteroffers mark the original Countered. *Checks:
tests/integration/test_trades.py — `test_player_on_ir_not_tradeable`, `test_their_drops_are_theirs_to_pick`.*
**2026-12-14 · Trades page visual update: every trade is one tile, its numbers as of the trade.** Open offers and
past trades look the same: each team's side in its own color (left = the proposer, right = the other team), a slash
between them in the status's color with the date, the status mark and its own label (Done, Offered, Accepted → to
the commissioner, Declined, Cancelled, Countered, Commissioner declined); the buttons for whoever acts next sit under
the tile. Each player shows his season MAX / AVG / GP as of the trade's latest move (only games over by then — the
Players page's numbers at that moment; commissioner: "stats as of the latest trade transaction date"). His cutout's
motion shadow is his NBA team's color, the same size on every player, trailing back toward the split (never the other
fantasy team's color). No spotlight, bokeh, bubbles or watermark. League trades: a Passed | All offers toggle (2026-12-17,
commissioner; was dead offers folded under "Offers that didn't happen"). Live trades 1–7 (the Oct 18 setup tests, all
dead) aren't shown. 2026-12-17: two tabs, Make a trade (offers for you, the builder, waiting on the commissioner, your
offers) | League trades, so Make a trade never runs into the trade list; no instruction copy ("Need room? Pick who you'd
drop", "Tap your players", "Your roster works" are gone). 2026-12-17 (commissioner): the builder is numbered steps —
1 Trade with (the team list; then that team, switchable), 2 Players (both rosters, You send ⇄ You get, then the roster
check: Players (max 7) and G / F / C / TM (min 1), a column per team after the deal, red ✗ when broken; Drop players only
when your side is over), 3 Send trade proposal. An offer for you has one button, Review, which opens the same steps with
the proposer locked in ("Offer from") and the offer filled in: Accept original proposal (only while the players are
unchanged; your own drops don't count as a change; "Subject to commissioner approval" under it), Send back trade proposal
(only once changed: your version goes to them, the original reads Countered) or Decline trade. *Protected by:* integration
`test_listing_shows_each_players_numbers_as_of_the_trade` (tests/integration/test_trades.py).
**2026-12-17 · Every team keeps at least one G, F, C and TM after a trade (commissioner).** Checked with the other
roster rules (max 7 active, IR not counted; everyone fits a spot) when sent, accepted and approved. A trade that leaves
the other team without one can't be sent (their drops can't fix it); being over 7 can (they drop on accept). With max 7
and one of each, everyone always fits a spot, so the roster check shows only these rows. Free-agent add/drop doesn't
check it. *Protected by:* integration `test_every_team_keeps_a_g_f_c` (tests/integration/test_trades.py).
**2026-10-29 · A traded player never reads as a free-agent move.** Every moved player carries how he moved — via =
'waivers' (won on a claim), 'trade' (got or sent in a trade) or none (free-agent add, plain drop) — on adds and drops
alike: the Transaction Log, Home's league activity and the player page's Transactions. *Protected by:* integration
`test_trade_moves_carry_via_trade` (tests/integration/test_waiver_period.py).
**2026-10-30 · Injury updates go in Transactions (Injury Updates tab).** Each injury sync compares the old report
with the new one and logs every change for pool players: newly listed, status changed (Day-To-Day → Out), return date
moved, or cleared (off the report). Comment-only edits aren't logged. Syncs run (Mondays
every 15 minutes 7 AM–11 PM, other days noon and 4 PM plus 6 PM and 8 PM on game days (2026-10-31), every day 1 AM Central); each row
shows the fantasy team that has the player now (FA if nobody). History starts 2026-10-30 — ESPN keeps no history, and players already on the report then get no row (commissioner: no backfill).
Each change is saved once (2026-11-30): from Nov 23 a second copy of the app (pickem.lbrt.net, redeployed from main
by a mistaken push) ran every sync alongside the real one, and both saved every change (298 extra rows, every player
on the current list twice). The same change in the same 5-minute slot is one row (unique index); a writer that sends
no slot gets one by default. The extras were deleted once (2026-11-30); startup code never rewrites rows. A later
repeat is a real change.
*Protected by:* `test_injury_log.py::test_two_copies_of_the_same_sync_save_each_change_once`,
`::test_a_writer_that_sends_no_slot_still_cant_save_a_change_twice`.
Only what matters by default: every status (the red-dot filter = Out / Out For Season / Suspension, yellow dot =
Day-To-Day; a change between them counts for both) and players at 15+ MPG and 20+ AVG. The filter and the MPG / AVG
columns are the same number: this season's actual once he has 4+ games, else his projection (italic) (2026-11-17: the
projection never moves off preseason — Ty Jerome at 30.6 MPG / 30.8 a game was hidden by his 18.0 / 16.0).
Filters: All (default) / red dot / yellow dot, MPG ≥, AVG ≥. A ?player= link shows all of that player's updates.
Layout (2026-10-30): Transactions is one sidebar entry with three tabs — Fantasy Transactions (/transactions),
Waiver Order (/waiver-order), Injury Updates (/injuries). Injury Updates is a table: When, Team, Player (headshot with
a dot for his status NOW), Change (cell shaded by where he ended up: green = healthy again, red = Out / out for season / suspended, yellow = Day-To-Day; newly listed reads "Healthy → Day-To-Day" (2026-10-30), same status with the return date moved reads "Out → Out", red when the date moved later, green when sooner), Injury, Return,
Missed so far (2026-11-09, was games since the report only: the whole current stretch, games sat in a row before the report + since it, grows as games go final; a later update on the same stretch shows the same count), Total out (the whole stint: missed so far + games still to come before his return date while Out; italic when it includes that estimate; cleared = what he missed before),
MPG and AVG (his projection, italic — the numbers the filters use). From / To date filters (ESPN's day, on the viewer's calendar), empty by default. AVG floor starts at 20. The same
player across syncs is matched by our player id, never ESPN's entry id (an update gets a new one).
The time shown is when ESPN posted the update (its entry's date); our sync's time is kept on record (synced_at).
Coming off the report has no ESPN entry left, so it shows the sync that saw it.
*Protected by:* integration tests/integration/test_injury_log.py.

## One truth per fact

**2026-10-18 · Every fact has one source; every page agrees (DATA.md).** Positions and NBA teams come from the season
pool, copied to the old player table by `truth.sync` (startup, any pool change, nightly, and the live pull when a box
score shows a new team; real trades move a player's NBA team to his latest game's team). Projections shown anywhere use `shown_max`. Ownership and spots come from the live
rosters; the draft from its permanent record; team identity from `fantasy_teams`. *Checks:*
`tests/integration/test_one_truth.py` (CI) and `scripts/data_audit.py` (run by `check_site.py` after every deploy).

**2026-12-13 · A traded player moves the moment he plays for his new team, and his week keeps both teams' games.**
Porter Jr. (BKN → NOP) played his first NOP game live while every page still had him on BKN until the 4 AM nightly:
no game today, his live points uncounted (Murphy, Poole, Mann, three others the same day). Now the live pull runs
`truth.sync` as soon as a box score lists a player for a team other than his pool team, played or not
(`truth.traded_in`), and the week view gives a player each date's game for the team he was with then — his first box
score for a team to his first for the next, his NBA team after his last (the pop-up's game log rule). *Checks:*
`tests/integration/test_traded_player_week.py`.

## Positions

**2026-10-17 · One position per player: the season pool's (role-based).** fantasy_players kept older G/F/C for 134
players (the pool load skipped existing rows), so seating, lineup rules and the transaction log disagreed with the
pages. A league vote (2026-10-17) kept the role-based positions; loading the pool now overwrites the position and the
commissioner's `reseat` draft action syncs every position from the pool and re-seats each auction team's buys. *Checks:
tests/integration/test_position_sync.py.*

## Logins

**2026-10-17 · Commissioner login links.** For a member who can't get into Discord (on his phone, forgot his password),
the commissioner can make a one-time login link for him (`POST /admin/users/{discord_id}/login-link?hours=12`): whoever
opens it is logged in as that member. One use, up to 24 hours, the same "Log in as …?" confirm page as the phone link
(previews can't spend it), never for a banned member. *Checks: tests/integration/test_phone_login_links.py.*

## Bid guide (Rec bid)

**2026-10-15 · Rebuilt as one ratio: value to you, not a price guess.** Rec bid = $1 + your spare money (left minus $1
per open spot) × his gap ÷ (his gap + a typical gap at each of your other open starting spots). His gap = his rank value
− the replacement for the spot he'd fill for you: your own G / F / C / TM still open → the next starter left after every
team fills that position; that spot filled → Flex, against the true replacement once every team's Flex is filled too;
Flex filled → bench only → $1. Typical gap = the middle of the players the room will take for that spot. No ^1.25 bend,
no "your share" step, no Flex cap, no room-wide price; other teams' money never moves it. Replaces the 2026-10-08/09
rules (Luka's Rec bid fell after Jokić and Wemby went high; every Flex guard flattened to one number). Simulator, 200
auctions vs 9 bot personalities: average finish 1.9 of 10 (old guide 3.5), $5 left unspent (old $40). *Protected by:*
`test_rec_bid.py` (never over safe max, better ≥ worse, bench-only = minimum, other teams' money never moves it, full
roster → none), across league setups.

**Rec bids are private** — only your own team's.

## Projections

**Season labels use the ending year:** '26 = 2025-26. The validation season is a strict holdout (never for fitting or
picking test players).

## Design

Design rules live in **`DESIGN.md`** (one home, not duplicated here).

## How we work

**Design first on the canvas for big UI changes; show screenshots, not descriptions.** Build only on an explicit go.

**Explain in plain English** — what's wrong today, what changes, what you'll notice. No code terms unless asked.

**Never push while a live draft is running** (it restarts the server). Check first.

**Parallel sessions edit this repo:** stage only your own files, never `git add -A`.

**Pasted design advice never overrides these decisions** — flag the conflict and ask.

**Every push runs the checks (GitHub Actions); Railway deploys only when they pass.** Change a rule on purpose →
update its check in the same commit.

**2026-10-11 · Prize pool.** $25 a person, optional buy-in; about $175 in the pot. $5 to the top score of each
regular-season week (18 weeks = $90). The rest ($85) to the playoffs, 60/30/10 rounded to the nearest $5:
1st $50, 2nd $25, 3rd $10. Shown on the Rules page and the group summary sheet. **2026-12-17:** the Rules page reads
the live pot from GET /winnings, the Winnings page's numbers (12 paid: $300, playoffs $210 → $125 / $65 / $20; it was
hard-coded at ~$175). **2026-12-17 · Weekly prizes have no tiebreaker (commissioner: "regular season wins are not
tiebroken so winnings will be split across teams in that case"):** teams tied for a week's top paid score split its
prize evenly; the Winnings tile shows each tied team and its share. *Protected by:* integration
`test_a_tied_top_score_splits_the_week` (tests/integration/test_winnings.py).

**2026-10-11 · 1+ Game % is live, like win %.** Played once this week (a healthy game, 2026-10-26) → 100%; the week over without a game → 0%.
Until then: ESPN Out (red dot) games before the return date count as missed; if he played his team's last game, his
preseason availability; if he's missed its last n games in a row, each next game at the measured chance after n, n+1, …
misses (box scores '22–'25: 88 / 48 / 36 / 31 / 27 / 23 / 15%, '26 checked), scaled by his own availability. The
yellow dot itself isn't used (no data behind it) — the missed games are.
*Protected by:* `tests/integration/test_play_prob.py`.

**2026-10-12 · Balanced matchup schedule.** Every team should face about the same strength of schedule. Strength = the
manager's average win % over the 2026 / 2025 / 2024 fantasy seasons (a season he missed counts .400; new managers
.400). The regular season is the round robin (one bye a week with an odd team count) with teams shuffled and each
cycle's rounds reordered; of 20,000 candidates, the kept one has byes even, the extra byes on the strongest teams (fewer
games = more luck in the record and less total points for — a handicap; a weaker team never gets 2 while a stronger
one gets 1), then the smallest spread in average opponent strength; it's saved as the week-by-week matchups. Runs when the draft completes; League Settings can rerun it.
*Protected by:* `tests/test_schedule_balance.py`.

**2026-10-12 · Two kinds of missing time in projections.** Games a player misses here and there (his availability)
lower every week's projection. Weeks he's ruled out for entirely (a known return date) are left out of the PROJ MAX /
MAX low / MAX high shown on the draft list and player card — those say how good his weeks are when he's active. The
season value (fantasy_pool.proj_max, which counts those weeks as zero) still drives ranking and the bid guide; EXP.
GAMES shows the missing time.

**2026-10-12 · Draft list rank value.** The list shows PROJ MAX as a player's weeks when he plays and ranks by a season
value where a whole week out counts as a replacement player (the best one left after every team fills its roster),
not zero — lineups are weekly, so a team starts someone else (and an IR stash costs no roster spot). Only while his
active weeks beat that replacement. The bid guide keeps the plain season value (commissioner: numbers, not the guide).

**2026-11-18 · Profile pictures are our own copy.** The site keeps a copy of each person's Discord picture and shows
that (`/avatars/<id>.png`), refreshed at every Discord login. Discord's own link dies when someone changes their picture
there, which left an empty ring. If we never got a copy and Discord's link is dead, the ring shows their first letter.
No bot token, no new permissions.
*Protected by:* `tests/integration/test_avatars.py`.
