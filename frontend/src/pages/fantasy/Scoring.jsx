import { useEffect, useState } from "react";
import FantasyShell from "../../components/fantasy/FantasyShell";
import LeagueHeader from "../../components/fantasy/LeagueHeader";
import { API_BASE, useFantasyApi } from "../../components/fantasy/data";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { GLOSSARY } from "../../components/fantasy/glossary";
import { API } from "../../utils/helpers";
import "./Scoring.css";

// Rules (sidebar "Rules", /scoring). 2026-12-17 (commissioner: "focus on large easily readable graphics and move the small
// text to details and collapse them"; "some things need to be explicit like roster requirements"; no "Your week"-style
// labels): every section is named for a rule (Roster with its roster lock, Scoring, IR, Waivers, Trades, Season, Prizes, Draft), shows
// the rule as a big graphic (spots, point values, the lock day, IR weeks, waiver days, trade steps and roster minimums,
// the season and bracket, prize money), and keeps all smaller text in rows that open on click (<details>). No small
// letter-spaced caps labels. Every number comes from the league: GET /scoring (rules; the calculator is scored by POST
// /scoring/preview, the same server code as real games), GET /league/settings (spots, IR, weeks, playoffs, draft, plus
// `constants`: lock minutes, waiver days, IR lock weeks, warm-up) and GET /winnings (the pot and each prize). Only the
// best-game example's three scores and the lock example's game days are made up. Content from DECISIONS.md.

const INPUTS = [
  ["pts", "PTS"], ["fgm", "FGM"], ["fga", "FGA"], ["fg3m", "3PM"], ["ftm", "FTM"], ["fta", "FTA"], ["oreb", "OREB"],
  ["dreb", "DREB"], ["ast", "AST"], ["stl", "STL"], ["blk", "BLK"], ["tov", "TO"], ["blkd", "BLKD"], ["clutch_pts", "Clutch"],
];
const SECTIONS = [["roster", "Roster"], ["scoring", "Scoring"], ["ir", "IR"], ["waivers", "Waivers"], ["trades", "Trades"], ["season", "Season"], ["prizes", "Prizes"], ["draft", "Draft"], ["glossary", "Glossary"]];
const SCHEDULES = { balanced: "Balanced: every team's opponents average about the same strength, going by each manager's win % over the last 3 seasons.", round_robin: "Round robin: everyone plays everyone, then again." };
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const GAME_DAYS = [1, 3, 5]; // the lock picture's made-up schedule: Tue, Thu, Sat
const PLACES = ["1st", "2nd", "3rd", "4th", "5th"];
const SPOT_ORDER = ["G", "F", "C", "TEAM", "FLEX", "BENCH"];
const SPOT = { G: ["G", "Guard"], F: ["F", "Forward"], C: ["C", "Center"], TEAM: ["TM", "NBA team"], FLEX: ["FLX", "Anyone"], BENCH: ["Bench", "No points"] };
const TYPE_NAMES = { snake: "Snake", snake_3rr: "Snake, 3rd-round reversal", linear: "Same order every round", auction: "Auction" };
const EXAMPLE = [["Mon", 31.5], ["Wed", 48], ["Sat", 22.5]]; // made-up scores for the week picture
const num = n => (Number.isInteger(n) ? String(n) : String(Math.round(n * 10) / 10));
const fmt = n => (n > 0 ? `+${num(n)}` : n < 0 ? `−${num(Math.abs(n))}` : "0");
const MD = d => new Date(`${d}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
const MON = d => new Date(`${d}T12:00:00`).toLocaleDateString(undefined, { month: "short" });
const secs = s => (s >= 60 && s % 60 === 0 ? `${s / 60} minute${s === 60 ? "" : "s"}` : `${s} seconds`);
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const hour = h => `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`;
// short names for the season strip's cells: Quarterfinals → QF, Semifinals → SF, the last round → Final
const short = (name, last) => (last ? "Final" : /finals?$/i.test(name) ? `${name[0].toUpperCase()}F` : name.slice(0, 3));

// One NBA team rule's points for a given points-allowed total (the "steps" / "threshold" rules), else null.
function allowedPoints(c, allowed) {
  if (c.stat !== "pts_allowed") return null;
  if (c.type === "steps") return allowed < c.below ? (c.below - Math.max(allowed, c.floor ?? -Infinity)) / (c.step || 1) * c.points : 0;
  if (c.type === "threshold") return allowed < c.below ? c.points : 0;
  return null;
}

// The bracket: standard seeding into 2^rounds slots (1 v 8, 4 v 5, 2 v 7, 3 v 6, …); slots past the last seed are
// byes. Returns each round's real games as [side, side] labels.
function bracket(teams, rounds) {
  let order = [1];
  while (order.length < 2 ** rounds.length) order = order.flatMap(s => [s, order.length * 2 + 1 - s]);
  let nodes = order.map(s => (s <= teams ? { seeds: [s], label: `Seed ${s}` } : null));
  return rounds.map(r => {
    const games = [], next = [];
    for (let i = 0; i < nodes.length; i += 2) {
      const a = nodes[i], b = nodes[i + 1];
      if (a && b) {
        games.push([a.label, b.label]);
        const seeds = [...a.seeds, ...b.seeds].sort((x, y) => x - y);
        next.push({ seeds, label: seeds.length <= 2 ? `${seeds.join("/")} winner` : `${r.name} winner` });
      } else next.push(a || b);
    }
    nodes = next;
    return { ...r, games };
  });
}

function Section({ id, n, title, children }) {
  return (
    <section id={id} className="ru-sec">
      <h2 className="ru-h"><span className="ru-n">{n}</span>{title}</h2>
      {children}
    </section>
  );
}

// The small print: one row per topic, closed until clicked.
function Fine({ items }) {
  const list = items.filter(Boolean);
  if (!list.length) return null;
  return (
    <div className="ru-fine">
      {list.map(([q, a]) => (
        <details key={q}>
          <summary>{q}</summary>
          <div className="ru-fine-a">{a}</div>
        </details>
      ))}
    </div>
  );
}

const LOCK = (
  <svg width="30" height="30" viewBox="0 0 24 24" aria-hidden="true">
    <rect x="5" y="10.5" width="14" height="10" rx="2" fill="currentColor" />
    <path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" stroke="currentColor" strokeWidth="2.2" fill="none" />
  </svg>
);

export default function Scoring() {
  const [scenario] = useFantasyScenario();
  const rules = useFantasyApi("scoring");
  const league = useFantasyApi("league/settings");
  const pot = useFantasyApi("winnings");
  const [line, setLine] = useState({ pts: 28, fgm: 10, fga: 20, fg3m: 3, ftm: 5, fta: 6, oreb: 2, dreb: 7, ast: 6, stl: 2, blk: 1, tov: 3, blkd: 1, clutch_pts: 4 });
  const [result, setResult] = useState(null);
  const [here, setHere] = useState("roster");

  useEffect(() => {
    let current = true;
    fetch(`${API}${API_BASE}/scoring/preview?scenario=${scenario}`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(line),
    }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(v => { if (current) setResult(v); });
    return () => { current = false; };
  }, [line, scenario]);

  // the index: the section you're reading
  useEffect(() => {
    const io = new IntersectionObserver(es => {
      const top = es.filter(e => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
      if (top) setHere(top.target.id);
    }, { rootMargin: "-20% 0px -70% 0px" });
    SECTIONS.forEach(([id]) => { const el = document.getElementById(id); if (el) io.observe(el); });
    return () => io.disconnect();
  }, [rules, league, pot]);

  const s = league?.settings;
  const k = league?.constants || {};
  const weeks = league?.weeks || [];
  const regular = weeks.filter(w => w.kind === "regular");
  const allStar = weeks.find(w => w.all_star);
  const byes = league?.playoff_byes || 0;
  const auction = s?.draft_type === "auction";
  const spots = s ? SPOT_ORDER.flatMap(t => Array(s.roster_slots[t] || 0).fill(t)) : [];
  const player = rules?.player || {};
  const team = rules?.team || {};
  const pw = Object.fromEntries((player.components || []).map(c => [c.id, c.points]));
  const p = id => pw[id] || 0;
  const playerBest = player.week !== "sum";
  const weekScore = playerBest ? Math.max(...EXAMPLE.map(e => e[1])) : EXAMPLE.reduce((a, e) => a + e[1], 0);
  const held = 98;
  const heldPts = (team.components || []).map(c => allowedPoints(c, held)).filter(v => v != null).reduce((a, b) => a + b, 0);
  const examples = [
    ["Makes a 3", 3 * p("pts") + p("fg3m")],
    ["Makes 2 of 3 free throws", 2 * p("pts") + p("ftx")],
    ["Misses a layup, gets blocked", p("fgx") + p("blkd")],
    pw.clutch_pts != null && ["Go-ahead 3 in clutch time", 3 * p("pts") + p("fg3m") + 3 * p("clutch_pts")],
    heldPts ? [`NBA team holds the opponent to ${held}`, heldPts] : null,
  ].filter(Boolean);
  const weights = Object.fromEntries((player.components || []).map(c => [c.label, c]));
  const glossary = GLOSSARY.map(([term, text]) => [term, weights[term] ? `${text} ${fmt(weights[term].points)} each.` : text]);
  const drafted = s?.draft_start_at ? new Date(s.draft_start_at) : null;
  const byeSeed = label => byes > 0 && /^Seed \d+$/.test(label) && Number(label.slice(5)) <= byes;
  const months = weeks.map((w, i) => (i === 0 ? MD(w.start) : MON(w.start) !== MON(weeks[i - 1].start) ? MON(w.start) : ""));
  const cols = weeks.reduce((a, w) => a + (w.calendar_weeks || 1), 0);
  const irWeeks = k.ir_lock_weeks ?? 4;
  const lockMin = k.lock_minutes ?? 5;
  const waiverDays = k.waiver_days ?? 2;
  const money = v => `$${Number(v || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  const prize = pot?.actual;
  const weekly = prize?.rows.find(r => r.kind === "week");
  const playoffPrizes = (prize?.rows || []).filter(r => r.kind === "playoff");
  const paidIn = (pot?.teams || []).filter(t => t.paid).length;
  const needs = s ? ["G", "F", "C", "TEAM"].filter(t => s.roster_slots[t]) : [];
  const sync = k.injury_sync;
  const firstGame = GAME_DAYS[0];

  return (
    <FantasyShell title="Rules">
      <LeagueHeader />
      <div className="ru">
        <div className="ru-body">
          <Section id="roster" n={1} title="Roster">
            {s && <>
              <div className="ru-spots">
                {spots.map((t, i) => (
                  <div key={i} className={`ru-spot ${t.toLowerCase()}${t === "BENCH" && spots[i - 1] !== "BENCH" ? " gap" : ""}`}><b>{SPOT[t][0]}</b><span>{SPOT[t][1]}</span></div>
                ))}
                {Array.from({ length: s.ir_slots || 0 }, (_, i) => <div key={`ir${i}`} className={`ru-spot ir${i === 0 ? " gap" : ""}`}><b>IR</b><span>Injured</span></div>)}
              </div>
              <p className="ru-say">Minimum 1 G, F, C and TM. Flex and Bench can be anyone. Only starters score.</p>
            </>}
            <Fine items={[
              ["Common strategy", "A backup G, F and C, so 2 of each, and only 1 NBA team, since teams aren't injury prone."],
              [`Fewer than ${spots.length || 7} players`, `You can roster fewer than ${spots.length || 7}. You can't make an illegal roster (more than ${spots.length || 7}, or a player with no spot he can play) through waivers, free agents, trades or moving players out of IR.`],
            ]} />

            <h3 className="ru-h3 part">Roster lock</h3>
            <div className="ru-days">
              {DAYS.map((d, i) => (
                <div key={d} className={`ru-day${i >= firstGame ? " locked" : ""}${GAME_DAYS.includes(i) ? " game" : ""}`}>
                  <span>{d}</span>
                  {i === firstGame ? <span className="ru-lockday">{LOCK}<i className="ru-ball" aria-label="first game" /></span> : GAME_DAYS.includes(i) ? <i className="ru-ball" aria-label="game" /> : null}
                </div>
              ))}
            </div>
            <p className="ru-say">{`Each player locks ${lockMin} minutes before his first game of the week, until next week.`}</p>
            <Fine items={[
              ["Empty spots", "A spot with nobody in it, or whose player has no game that week, locks when the week's last NBA team plays its first game."],
              ["Adding someone mid-week", "If his first game this week hasn't started, he can go into an open spot he fits this week. If it has, he starts next week."],
              ["Dropping someone", "Anyone, any time, locked or not, except a player locked on IR. If he'd already locked this week, he still counts for you this week."],
            ]} />
          </Section>

          <Section id="scoring" n={2} title="Scoring">
            <div className="ru-best">
              {EXAMPLE.map(([d, v]) => <div key={d} className={`ru-game${playerBest && v === weekScore ? " best" : ""}`}><span>{d}</span><b>{num(v)}</b></div>)}
              <span className="ru-arrow" aria-hidden="true">→</span>
              <div className="ru-wk"><span>Week</span><b>{num(weekScore)}</b></div>
            </div>
            <p className="ru-say">{playerBest ? "A player's week is his best game." : "A player's week is all his games added up."}</p>
            <h3 className="ru-h3">Players <span className="ru-pos g">G</span><span className="ru-pos f">F</span><span className="ru-pos c">C</span></h3>
            {rules === undefined ? <p className="ru-say">Loading…</p> : !rules ? <p className="ru-say">Couldn't load the rules.</p> : (
              <div className="ru-tiles six">
                {(player.components || []).map(c => <div key={c.id} className="ru-tile"><b className={c.points < 0 ? "neg" : ""}>{fmt(c.points)}</b><span>{c.name}</span></div>)}
              </div>
            )}
            <h3 className="ru-h3">NBA teams <span className="ru-pos team">TM</span></h3>
            <div className="ru-tiles wide">
              {(team.components || []).map(c => (
                <div key={c.id} className="ru-tile"><b>{fmt(c.points)}</b><span>{c.name}{c.type === "per_stat" || c.type === "steps" ? ", each" : ""}</span></div>
              ))}
            </div>
            <Fine items={[
              ["Matchups", "Add up your starters; the higher score wins the week. A tie is half a win for each team."],
              ["NBA teams' week", team.week === "best_game" ? "An NBA team scores its best game of the week too." : "An NBA team scores its games that week added up."],
              pw.clutch_pts != null && ["Clutch time", `The last 5:00 of the 4th quarter or overtime, with the score within 5 before the shot. Each clutch point gets ${fmt(pw.clutch_pts)} on top of the point itself.`],
              ["Players traded in the NBA", "He's on his new team as soon as a box score lists him for it. His games for both teams that week count."],
              ["Examples", <table className="ru-tb"><tbody>{examples.map(([t, v]) => <tr key={t}><td>{t}</td><td className="p">{fmt(v)}</td></tr>)}</tbody></table>],
              ["Calculator", <>
                <div className="ru-calc">
                  {INPUTS.map(([key, name]) => (
                    <label key={key}>{name}
                      <input type="number" min={0} value={line[key] ?? 0} onChange={e => setLine(l => ({ ...l, [key]: Math.max(0, Number(e.target.value) || 0) }))} />
                    </label>
                  ))}
                </div>
                {result && (
                  <div className="ru-calc-out">
                    <span>{Object.entries(result.breakdown).filter(([, v]) => v !== 0).map(([key, v]) => `${(player.components || []).find(c => c.id === key)?.label || key} ${fmt(v)}`).join(" · ")}</span>
                    <b>{num(result.fantasy_points)}</b>
                  </div>
                )}
              </>],
            ]} />
          </Section>

          <Section id="ir" n={3} title="IR">
            <div className="ru-irweeks">
              {Array.from({ length: irWeeks }, (_, i) => <div key={i} className="on"><b>Wk {2 + i}</b><span>IR</span></div>)}
              <div><b>Wk {2 + irWeeks}</b><span>Back</span></div>
            </div>
            <p className="ru-say">{`Out or Day-to-Day only. Locked ${irWeeks} weeks: no moves, drops or trades.`}</p>
            <Fine items={[
              ["Who can go on IR", "Players on ESPN's injury report as Out, Out for Season or Day-to-Day (a red or yellow dot). Not NBA teams. You confirm before he moves."],
              ["How the weeks count", `Moved before his lock this week: this week and the next ${irWeeks - 1} (above: moved in Week 2). Moved after it: the next ${irWeeks}. Moved before the season: Weeks 1–${irWeeks}.`],
              ["Getting him back", "Once his last IR week has started, you can move him or drop him for the next week. Looking at a later week on your Roster doesn't free him any sooner."],
              ["Leaving him on IR", "Allowed. If he's still there when his week locks, he's locked there that week like any other spot."],
              ["Putting someone else on IR", "Swap him with the player on IR, once that player is free."],
              ["Spots", s ? `${s.ir_slots} IR spot${s.ir_slots === 1 ? "" : "s"}, on top of your ${spots.length}. IR doesn't count toward your roster and never scores.` : null],
              ["Injury dots", <dl className="ru-rows">
                <div><dt><span className="ru-dot out" aria-hidden="true" />Out</dt><dd>ESPN lists him as out (or out for the season). His games before ESPN's expected return date read OUT on your Roster.</dd></div>
                <div><dt><span className="ru-dot dtd" aria-hidden="true" />Day-to-day</dt><dd>He might play. He projects as usual.</dd></div>
                {sync && <div><dt>Updated</dt><dd>{`Every ${sync.monday_every_min} minutes on Mondays, ${hour(sync.monday_from)}–${hour(sync.monday_to)} CT; ${hour(sync.night_hour)} CT every day; ${(sync.daily_hours || []).map(hour).join(" and ")} CT the other days, plus ${(sync.game_day_hours || []).map(hour).join(" and ")} CT on game days.`}</dd></div>}
              </dl>],
            ]} />
          </Section>

          <Section id="waivers" n={4} title="Waivers">
            <div className="ru-lanes">
              <div className="ru-lane"><div className="ru-cell"><b>Free agent</b></div><span className="ru-arrow" aria-hidden="true">→</span><div className="ru-cell now"><b>Yours now</b></div></div>
              <div className="ru-lane"><div className="ru-cell"><b>Dropped</b></div><span className="ru-arrow" aria-hidden="true">→</span><div className="ru-cell wait"><b>{plural(waiverDays, "day")}</b><span>on waivers</span></div><span className="ru-arrow" aria-hidden="true">→</span><div className="ru-cell"><b>Best claim</b><span>wins him</span></div></div>
            </div>
            <p className="ru-say">On waivers nobody can just add him, not even the team that dropped him.</p>
            <Fine items={[
              ["Claim order", "Resets at the first lock of each matchup (a 2-week playoff round resets once) to reverse standings as they stood then: lowest win % first, then fewest points. Win a claim and you go to the back of the line until the next reset."],
              ["No claim", "He becomes a free agent."],
              ["Claims with a drop", "A claim can name a player to drop if it wins. If the claim stops working (that player leaves your roster, or there's no room), it's cancelled right away."],
              ["When a drop skips waivers", "Added and dropped before he locked into anyone's lineup since you got him: he goes straight back to free agency. Traded for a player who's locked on his old team this week? Dropping him is a real drop, so waivers."],
            ]} />
          </Section>

          <Section id="trades" n={5} title="Trades">
            <div className="ru-steps">
              <div><b>1</b><span>You send it</span></div>
              <div><b>2</b><span>They accept</span></div>
              <div><b>3</b><span>Commissioner approves</span></div>
            </div>
            {s && <>
              <h3 className="ru-h3">Both rosters after the trade</h3>
              <div className="ru-tiles six">
                <div className="ru-tile"><b>{spots.length}</b><span>players max</span></div>
                {needs.map(t => <div key={t} className={`ru-tile pos ${t.toLowerCase()}`}><b>{SPOT[t][0]}</b><span>at least 1</span></div>)}
                <div className="ru-tile ir"><b>IR</b><span>can't be traded</span></div>
              </div>
            </>}
            <Fine items={[
              ["Making room", "You pick your own drops when you send. Theirs are theirs to pick: a 2-for-1 is fine to send, and they make room before they can accept."],
              ["Instead of accepting", "They can send back their own version, or decline."],
              ["Drops in a trade", "Happen when the commissioner approves, and go on waivers. Nothing moves before that."],
              ["Players already locked this week", "Count for their old team this week and their new team from next week."],
              ["Cancelling", "You can cancel your offer until the commissioner approves it."],
              ["Who sees it", "Everyone. Every trade shows on League trades."],
            ]} />
          </Section>

          <Section id="season" n={6} title="Season">
            {s && <>
              <div className="ru-card">
                <div className="ru-season" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
                  {weeks.map(w => (
                    <div key={w.week} title={`${w.label} · ${MD(w.start)} – ${MD(w.end)}`} className={w.kind === "playoffs" ? "po" : w.all_star ? "as" : ""}
                      style={{ gridColumn: `span ${w.calendar_weeks || 1}` }}>
                      {w.kind === "playoffs" ? (w.legs > 1 ? `${w.round_index === s.playoff_rounds.length - 1 ? "F" : short(w.round)}${w.leg}` : short(w.round || w.label, w === weeks[weeks.length - 1])) : w.all_star ? "AS" : w.week}
                    </div>
                  ))}
                </div>
                <div className="ru-months" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
                  {weeks.map((w, i) => <span key={w.week} style={{ gridColumn: `span ${w.calendar_weeks || 1}` }}>{months[i]}</span>)}
                </div>
              </div>
              <p className="ru-say">{`${regular.length} weeks, Monday to Sunday. Top ${s.playoff_teams} make the playoffs${byes > 0 ? `; top ${byes} skip the first round` : ""}.`}</p>
              <div className="ru-card">
                <div className="ru-bracket" style={{ gridTemplateColumns: `repeat(${s.playoff_rounds.length}, minmax(0, 1fr))` }}>
                  {bracket(s.playoff_teams, s.playoff_rounds).map(r => (
                    <div key={r.name} className="ru-col">
                      <span className="k">{r.name}{r.weeks > 1 ? ` · ${r.weeks} weeks` : ""}</span>
                      {r.games.map(([a, b]) => <div key={a + b} className="ru-m"><span className={byeSeed(a) ? "bye" : ""}>{a}</span><span className={byeSeed(b) ? "bye" : ""}>{b}</span></div>)}
                    </div>
                  ))}
                </div>
              </div>
            </>}
            {s && <Fine items={[
              ["Schedule", `${SCHEDULES[s.matchup_schedule] || s.matchup_schedule} ${s.cutoff_days ? `The regular season ends ${s.cutoff_days} days before the NBA's does.` : "The regular season runs to the NBA's last week."}`],
              ["Standings and tiebreakers", "Win % first (a tie is half a win). Then head-to-head (only if every tied team has played every other), points scored per week, fewest points allowed per week, and last, who paid in first (the commissioner pays last)."],
              ["When a matchup counts", "As soon as neither side has a game left."],
              s.fuse_all_star && allStar && ["All-Star break", `The All-Star week and the week after it are one ${allStar.calendar_weeks}-week matchup.${playerBest ? " Still one best game." : ""}`],
              s.playoff_rounds.some(r => r.weeks > 1) && ["Two-week rounds", "Each week is its own week, with its own lineup and best game. The two weeks add up."],
              s.playoff_teams >= 4 && ["3rd place", "The semifinal losers play each other over the championship weeks."],
            ]} />}
          </Section>

          <Section id="prizes" n={7} title="Prizes">
            {prize && <>
              <div className="ru-tiles five">
                <div className="ru-tile"><b>{money(prize.pool)}</b><span>in the pot</span></div>
                {weekly && <div className="ru-tile"><b>{money(weekly.amount)}</b><span>top score each week, ties split</span></div>}
                {playoffPrizes.map((r, i) => <div key={i} className="ru-tile"><b>{money(r.amount)}</b><span>{PLACES[i] || `${i + 1}th`} place</span></div>)}
              </div>
              <Fine items={[
                ["Buy-in", `${money(pot.settings.buy_in)} a person, optional. ${paidIn} paid in. Only teams that paid in collect.`],
                ["Weekly prizes", `${plural(pot.regular_weeks, "week")} × ${money(weekly?.amount)} = ${money(prize.regular)}, to the top score among teams that paid in. No tiebreaker: teams tied for the top score split it.`],
                ["Playoff prizes", `The other ${money(prize.playoff)}, ${pot.settings.split.join(" / ")}${pot.settings.round_to ? `, rounded to ${money(pot.settings.round_to)}; 1st takes the difference` : ""}.`],
              ]} />
            </>}
          </Section>

          <Section id="draft" n={8} title="Draft">
            {s && <>
              <div className="ru-tiles">
                <div className="ru-tile"><b>{auction ? "Auction" : TYPE_NAMES[s.draft_type] || s.draft_type}</b><span>draft</span></div>
                {auction && <div className="ru-tile"><b>{money(s.auction_budget)}</b><span>per team</span></div>}
                <div className="ru-tile"><b>{spots.length}</b><span>players each</span></div>
                {drafted && <div className="ru-tile"><b>{drafted.toLocaleDateString(undefined, { month: "short", day: "numeric" })}</b><span>draft day</span></div>}
              </div>
              <Fine items={[
                drafted && ["Start", `${drafted.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" })}, after a ${k.warmup_seconds ?? 10}-second warm-up.`],
                !auction && ["Pick clock", `${secs(s.pick_seconds)}${s.pick_seconds_by_round?.length ? ` (rounds 1–${s.pick_seconds_by_round.length}: ${s.pick_seconds_by_round.map(secs).join(", ")})` : ""}. If it runs out, the first player in your queue who fits is picked, else the best available.`],
                auction && ["Nominating", `Teams take turns in draft order, ${secs(s.nomination_seconds)} each (${secs(s.late_nomination_seconds ?? 15)} once no team has more than $${Math.floor(s.auction_budget / 4)} left). If time runs out, the first player in your queue who fits is nominated at $${s.auction_min_bid}, else the best available.`],
                auction && ["Bidding", `Each bid beats the high bid by at least ${s.auction_min_raise_pct}% of it, rounded up ($1 at least). The clock starts at ${secs(s.bid_seconds)}; every bid adds ${secs(s.bid_increment_seconds ?? 3)}, up to ${secs(s.bid_seconds)} again.`],
                auction && s.auction_open_step_ms > 0 && ["Who can bid first", `The team after the nominator can bid right away; each team after it waits ${s.auction_open_step_ms / 1000} seconds more.`],
                auction && ["Money", `You can spend everything on one player. Once you can't afford $${s.auction_min_bid}, you're done, and your roster is who you won.`],
              ]} />
            </>}
          </Section>

          <Section id="glossary" n={9} title="Glossary">
            <Fine items={glossary} />
          </Section>
        </div>

        <nav className="ru-index" aria-label="Sections">
          {SECTIONS.map(([id, t], i) => <a key={id} href={`#${id}`} className={here === id ? "on" : ""}><b>{i + 1}</b>{t}</a>)}
        </nav>
      </div>
    </FantasyShell>
  );
}
