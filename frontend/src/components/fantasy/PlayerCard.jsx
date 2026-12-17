import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CARD_EVENT, getCardActions } from "./cardEvents";
import { API_BASE, TEST_SEASON, entityPath, seasonOf, useFantasyApi } from "./data";
import { useCached } from "./cache";
import { Headshot, NbaTeamSquare } from "./RosterBits";
import { NBA_TEAMS, nameLines } from "./nbaTeams";
import { ctDateTime, ctMonthDay, dateRange } from "./format";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { API } from "../../utils/helpers";
import GlossaryButton from "./GlossaryButton";
import { InjuryDot } from "./InjuryDot";
import { backText, injuryKind, injuryWord, useInjuries } from "./injuries";
import "./PlayerCard.css";
import "../../pages/fantasy/player/PlayerPage.css";
import { ART_FONTS, popupBorder, popupStats } from "../../pages/fantasy/player/art";
import loadFont from "../../utils/loadFont";

// The pop-up any player / NBA team name opens (one per page, mounted by FantasyShell). Design: canvas
// "Player card" boards. Tabs: Actual (this season so far) · Projected · '26 · '25 · '24 · '23, all tables.
// MAX = best game of a fantasy week, AVG = fantasy points per game; projections in italics. A page can put
// its own buttons in the header (the draft room: + Queue / Draft) via setCardActions. Esc / tap outside closes.

const TABS = [["actual", "Actual"], ["proj", "Projected"], ["2025-26", "'26"], ["2024-25", "'25"], ["2023-24", "'24"], ["2022-23", "'23"]];
const f1 = v => (v == null ? "—" : Number(v).toFixed(1));
const signed = v => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v * 10) / 10)}`;
const MD = ctMonthDay;
const range = dateRange;
const mean = xs => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null);
const FUSED = 6; // a week with 6+ games is two calendar weeks counted as one (All-Star, the final)

// through the visit's store (cache.js): a pop-up opened before (or preloaded) shows at once
const useJson = url => useCached(url);

function Kv({ items }) {
  return (
    <div className="pc-kv">
      {items.map(([label, value, sub, italic]) => (
        <div key={label}><b className={italic ? "pj" : ""}>{value}{sub != null && <small>{sub}</small>}</b><span>{label}</span></div>
      ))}
    </div>
  );
}

function Breakdown({ bd, rules }) {
  if (!bd) return null;
  const cats = rules.filter(r => r.key in bd);
  const half = Math.ceil(cats.length / 2);
  return [cats.slice(0, half), cats.slice(half)].map((part, i) => (
    <table key={i} className="pc-tb">
      <thead><tr>{part.map(r => <th key={r.key} title={r.name}>{r.label}</th>)}</tr></thead>
      <tbody><tr>{part.map(r => <td key={r.key} className={bd[r.key] < 0 ? "neg" : ""}>{signed(bd[r.key])}</td>)}</tr></tbody>
    </table>
  ));
}

// The pop-up is a glance and never scrolls (commissioner, 2026-10-14): summaries and the last few weeks / games only;
// every week, the full game log and the rest live on the player page.
const RECENT = 5;

// The week strip (ScheduleStrip, below): every fantasy week, played and to come, scrolling sideways.
// 2026-27 in two rows, projected over actual — the Overview's Seasons columns, compressed (scrolls sideways when
// wider than the card). Players: fantasy points per game by category; NBA teams: per game by scoring part. (2026-10-20)
const P_CATS = [["pts", "PTS"], ["fg3m", "3PTM"], ["clutch_pts", "Clutch"], ["fgx", "FG-"], ["ftx", "FT-"], ["blkd", "BLKD"],
  ["ast", "AST"], ["tov", "TO"], ["oreb", "OREB"], ["dreb", "DREB"], ["stl", "STL"], ["blk", "BLK"]];
function SeasonMini({ page }) {
  const team = !!page.part_labels;
  const actual = (page.seasons || []).find(s => s.season === "'27" && !s.proj);
  const rows = [["Projected", page.proj_row, true], ["Actual", actual, false]].filter(([, r]) => r);
  if (!rows.length) return null;
  const cols = team ? page.part_labels.map(([k, l]) => [k, l]) : P_CATS;
  const val = (r, k) => (team ? r.parts?.[k] : r.cat?.[k]);
  const v1 = v => (v == null ? "" : (Math.round(v * 10) / 10).toFixed(1).replace("-", "−"));
  return (
    <div className="pc-mini">
      <table>
        <thead><tr><th className="l">2026-27</th><th>GP</th>{!team && <th>MPG</th>}<th>MAX</th><th>AVG</th>{cols.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
        <tbody>
          {rows.map(([label, r, proj]) => {
            const c = v => (proj ? <i>{v}</i> : v);
            return (
              <tr key={label}>
                <td className="l">{label}</td><td>{c(r.gp == null ? "" : Math.round(r.gp))}</td>{!team && <td>{c(v1(r.mpg))}</td>}
                <td>{c(v1(r.max))}</td><td>{c(v1(r.avg))}</td>{cols.map(([k]) => <td key={k}>{c(v1(val(r, k)))}</td>)}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// Games by fantasy week (2026-11-30, commissioner): in the header's empty space, one column per week of the league's
// schedule (regular weeks, then the playoff rounds; a round in legs shares one label), his NBA team's games stacked in
// it — played / missed / still to come. From the schedule and the player page's availability, nothing per season here.
// room for 5 games a week (.pc-gbw-c height): the header never grows; a 6th would overflow, not hide
const roundAbbr = name => (/quarter/i.test(name) ? "QF" : /semi/i.test(name) ? "SF" : /champ|final/i.test(name) ? "F" : name.charAt(0));
const gbwSq = g => (g.p === 1 ? "on" : g.p === 0 ? "off" : "up");
const gbwWhy = g => `${MD(g.d)} ${g.p === 0 ? `${g.o} · ${g.r && g.r !== "Did not play" ? g.r : "DNP"}` : `vs ${g.o}`}`;
function GbwCols({ cs }) {
  return (
    <div className="pc-gbw-cols">
      {cs.map(c => <span key={c.w.week} className="pc-gbw-c" title={c.tip}>{c.gs.map(g => <i key={g.d} className={gbwSq(g)} title={gbwWhy(g)} />)}</span>)}
    </div>
  );
}
function GamesByWeek({ hist, weeks, season }) {
  const s = (hist || []).find(x => x.season === season);
  if (!s || !weeks?.length) return null;
  const done = s.done ?? s.games.length;
  const col = w => {
    const gs = s.games.filter(g => g.d >= w.start && g.d <= w.end);
    const n = k => gs.filter(k).length, played = n(g => g.p === 1), missed = n(g => g.p === 0), left = gs.length - played - missed;
    const tip = `${w.label || `Week ${w.week}`} · ${left === gs.length ? `${gs.length} ${gs.length === 1 ? "game" : "games"}`
      : `${played} played${missed ? `, ${missed} missed` : ""}${left ? `, ${left} to come` : ""}`}`;
    return { w, gs, tip };
  };
  const reg = weeks.filter(w => w.kind === "regular").map(col);
  const po = weeks.filter(w => w.kind !== "regular").map(col);
  // playoff rounds: consecutive weeks with the same label before " · " (Championship · Leg 1 / Leg 2) share one letter
  const rounds = [];
  for (const c of po) {
    const name = (c.w.label || "").split(" · ")[0];
    const last = rounds[rounds.length - 1];
    if (last && last.name === name) last.n += 1; else rounds.push({ name, n: 1 });
  }
  return (
    <div className="pc-gbw" aria-label={`Games played: ${done - s.missed} of ${done}`}>
      <div className="pc-gbw-n"><span>Games</span><b>{done - s.missed}</b><small>of {done}</small></div>
      <div className="pc-gbw-grid">
        <div>
          <GbwCols cs={reg} />
          <div className="pc-gbw-cols lab"><em>WK</em>{reg.map((c, i) => <span key={c.w.week}>{i === 0 || i === reg.length - 1 ? c.w.week : ""}</span>)}</div>
        </div>
        {po.length > 0 && (
          <div>
            <GbwCols cs={po} />
            <div className="pc-gbw-cols lab">{rounds.map((r, i) => <span key={i} className={r.n > 1 ? "leg" : ""} style={{ width: `calc(${r.n} * var(--gbw-sq) + ${r.n - 1} * var(--gbw-gap))` }}>{roundAbbr(r.name)}</span>)}</div>
          </div>
        )}
      </div>
    </div>
  );
}

// 2026-12-13 (commissioner: "have the ability to scroll through the weeks below"): every fantasy week in one row
// that scrolls sideways, same height as before. A week with games played: his MAX for it (big), each game's fantasy
// points in order ("out" for a game he missed, "N left" for games still to come), the projection in italics. A week
// not started: games and projection, as before. Opens with STRIP_BEFORE played weeks to the left of the current
// week. Phones swipe; desktop drags, scrolls (wheel / trackpad), clicks ‹ › or uses the arrow keys, a week a step.
const STRIP_BEFORE = { 8: 3, 4: 1 }; // weeks on screen → played weeks shown before the current one
// one line per cell: "Week 18" (the dates show it runs 2 weeks), "Championship" (each leg has its own dates)
const wkName = w => (w.kind === "regular" ? `Week ${w.week}` : (w.label || `Week ${w.week}`).split(" · ")[0]);
const fpText = v => (Number.isInteger(v) ? String(v) : v.toFixed(1)).replace("-", "−");
function ScheduleStrip({ proj, weeks, games, inj }) {
  const ref = useRef(null);
  const drag = useRef(null);
  const [edge, setEdge] = useState({ l: false, r: false });
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "America/Chicago" });
  const byWeek = Object.fromEntries((proj?.weeks || []).map(w => [w.week, w]));
  const done = {}, left = {}, lastLeft = {};
  for (const g of games || []) {
    if (g.week == null) continue;
    if (g.up) { left[g.week] = (left[g.week] || 0) + 1; if (!(lastLeft[g.week] > g.date)) lastLeft[g.week] = g.date; }
    else (done[g.week] ||= []).push(g);
  }
  // 2026-12-16 (Jimmy Butler, out all season): a week he played none of so far, with the rest of it inside his current
  // Out (back after its last game to come, or no return date), is red "Out" like a week ruled out ahead of time
  const outNow = injuryKind(inj) === "out";
  const sat = (w, fps) => !fps.length && (!left[w.week] || (outNow && !(inj.return_date && inj.return_date <= lastLeft[w.week])));
  const list = (weeks || []).filter(w => byWeek[w.week] || done[w.week]);
  const nowIdx = list.findIndex(w => w.end >= today);

  const target = useRef(null); // the week a step is heading to, so quick presses add up instead of cutting each other short
  const settle = useRef(0);
  const cellW = () => ref.current?.firstElementChild?.getBoundingClientRect().width || 0;
  const edges = () => {
    const el = ref.current;
    if (el) setEdge({ l: el.scrollLeft > 2, r: el.scrollLeft + el.clientWidth < el.scrollWidth - 2 });
  };
  const go = i => {
    const el = ref.current, w = cellW();
    if (!el || !w) return;
    const last = Math.max(0, el.children.length - Math.round(el.clientWidth / w));
    target.current = Math.min(Math.max(i, 0), last);
    el.scrollTo({ left: el.children[target.current].offsetLeft - el.children[0].offsetLeft, behavior: "smooth" });
  };
  const step = d => { const w = cellW(); if (w) go((target.current ?? Math.round(ref.current.scrollLeft / w)) + d); };
  const scrolled = () => {
    edges();
    clearTimeout(settle.current);
    settle.current = setTimeout(() => { target.current = null; }, 200);
  };

  // first paint = final position: the current week in place before the strip shows
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || !list.length) return;
    const per = Math.round(el.clientWidth / (cellW() || 1));
    const at = nowIdx < 0 ? list.length - 1 : Math.max(0, nowIdx - (STRIP_BEFORE[per] ?? 1));
    el.scrollLeft = el.children[at].offsetLeft - el.children[0].offsetLeft;
    edges();
  }, [list.length]); // eslint-disable-line react-hooks/exhaustive-deps

  // a week's name and games stay on one line (a second line would make every week taller): the rare one that doesn't
  // fit its cell (Quarterfinals, 4 games with halves, on a phone) shrinks its own type until it does — measured before paint
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const fit = () => el.querySelectorAll(".pc-wk-l, .pc-wk-fp").forEach(s => {
      s.style.fontSize = "";
      if (s.scrollWidth > s.clientWidth) s.style.fontSize = `${Math.floor((22 * s.clientWidth) / s.scrollWidth) / 2}px`;
    });
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, [list.length]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    // a mouse wheel scrolls up/down: one week per notch (trackpads' sideways swipes scroll natively)
    let acc = 0, last = 0;
    const wheel = e => {
      if (Math.abs(e.deltaX) >= Math.abs(e.deltaY)) return;
      e.preventDefault();
      acc += e.deltaY;
      if (Math.abs(acc) < 30 || Date.now() - last < 180) return;
      step(Math.sign(acc)); acc = 0; last = Date.now();
    };
    const key = e => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      if (e.target.closest?.("input, textarea, select, [contenteditable]")) return;
      e.preventDefault();
      step(e.key === "ArrowLeft" ? -1 : 1);
    };
    el.addEventListener("wheel", wheel, { passive: false });
    window.addEventListener("keydown", key);
    return () => { el.removeEventListener("wheel", wheel); window.removeEventListener("keydown", key); };
  }, [list.length]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!list.length) return null;
  // desktop drag (mouse only; touch scrolls natively): snapping is off while dragging, then lands on the nearest week
  const down = e => {
    if (e.pointerType !== "mouse" || e.button !== 0) return;
    drag.current = { x: e.clientX, left: ref.current.scrollLeft };
    ref.current.setPointerCapture(e.pointerId);
    ref.current.classList.add("drag");
  };
  const move = e => { if (drag.current) ref.current.scrollLeft = drag.current.left - (e.clientX - drag.current.x); };
  const up = () => {
    if (!drag.current) return;
    drag.current = null;
    const el = ref.current, w = cellW();
    el.classList.remove("drag");
    if (w) go(Math.round(el.scrollLeft / w));
  };

  return (
    <div className="pc-sched-wrap">
      <button type="button" className={`pc-sched-btn${edge.l ? "" : " off"}`} aria-label="Earlier weeks" onClick={() => step(-1)}>‹</button>
      <div className="pc-sched" ref={ref} aria-label="Weeks" onScroll={scrolled}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        {list.map((w, i) => {
          const p = byWeek[w.week], out = p && p.games && p.plays === 0;
          const rows = done[w.week];
          const cls = `pc-wk${out ? " out" : ""}${i === nowIdx && w.start <= today ? " now" : ""}`;
          const projText = p ? (out ? "Out" : f1(p.e_on ?? p.e)) : " ";
          if (!rows) {
            return (
              <div key={w.week} className={cls}>
                <span className="pc-wk-l" title={w.label}>{wkName(w)}</span>
                <span className="pc-wk-d">{range(w.start, w.end)}</span>
                {/* the games he can play: 0 while he's out, only those from his return date on in the week he's back */}
                <b>{p.can ?? p.games}</b><span className="pc-wk-g">{(p.can ?? p.games) === 1 ? "game" : "games"}</span>
                <span className="pc-wk-p">{projText}</span>
              </div>
            );
          }
          const fps = rows.filter(g => g.fp != null).map(g => g.fp);
          const seq = rows.map(g => (g.fp != null ? fpText(g.fp) : "out"));
          if (left[w.week]) seq.push(`${left[w.week]} left`);
          const gone = sat(w, fps);
          return (
            <div key={w.week} className={gone ? `pc-wk out${i === nowIdx && w.start <= today ? " now" : ""}` : cls}>
              <span className="pc-wk-l" title={w.label}>{wkName(w)}</span>
              <span className="pc-wk-d">{range(w.start, w.end)}</span>
              <b>{fps.length ? f1(Math.max(...fps)) : "—"}</b>
              <span className="pc-wk-g pc-wk-fp">{seq.join("\u200a·\u200a")}</span>
              <span className="pc-wk-p">{gone ? "Out" : projText}</span>
            </div>
          );
        })}
      </div>
      <button type="button" className={`pc-sched-btn${edge.r ? "" : " off"}`} aria-label="Later weeks" onClick={() => step(1)}>›</button>
    </div>
  );
}

function ProjectedTab({ proj }) {
  if (!proj) return <p className="pc-empty">No projection for him this season.</p>;
  // Weeks he's ruled out for entirely (a known return date: games but 0 expected to play) are left out of PROJ MAX /
  // low / high — they show how good his weeks are when he's active; occasional missed games (availability) stay in.
  const out = w => w.games && w.plays === 0;
  const wk = (proj.weeks || []).filter(w => w.games && !out(w));
  const active = (proj.weeks || []).filter(w => !out(w));
  // shown values are his weeks when he plays them (the *_on values): only his scattered misses inside a week count
  // the server's numbers (board.py) when it sends them, so the pop-up shows exactly what the draft list and player page do
  const sh = proj.shown || {};
  const projMax = sh.max ?? (active.length ? mean(active.map(w => w.e_on ?? w.e)) : proj.proj_max);
  const low = sh.max_low ?? (wk.length ? mean(wk.map(w => w.p25_on ?? w.p25)) : proj.max_low);
  const high = sh.max_high ?? (wk.length ? mean(wk.map(w => w.p90_on ?? w.p90)) : proj.max_high);
  // Games he's expected to play this season (availability + current injuries); "plays" per week below.
  // scaled to a full 82: the fantasy season stops before the NBA's does
  const sched = (proj.weeks || []).reduce((n, w) => n + (w.games || 0), 0);
  const games = sh.gp ?? (sched && (proj.weeks || []).some(w => w.plays != null)
    ? (proj.weeks || []).reduce((n, w) => n + (w.plays || 0), 0) / sched * 82 : null);
  const groups = {};
  for (const w of wk) if (w.games < FUSED) (groups[w.games] ||= []).push(w);
  return (
    <>
      <Kv items={[["Proj max", f1(projMax), null, false], ["Proj avg", f1(proj.proj_avg), null, false],
        [<>Proj max<sub>low</sub></>, f1(low), null, false], [<>Proj max<sub>high</sub></>, f1(high), null, false],
        ...(games != null ? [["Exp. games / 82", Math.round(games), null, false]] : [])]} />
      <div className="pc-two">
        <div>
          <div className="pc-st">Weeks by games</div>
          <table className="pc-tb">
            <thead><tr><th className="l">Games</th><th>Weeks</th><th>Max<sub>low</sub></th><th>Max</th><th>Max<sub>high</sub></th></tr></thead>
            <tbody>
              {Object.entries(groups).map(([g, ws]) => (
                <tr key={g}><td className="l">{g}</td><td>{ws.length}</td><td>{f1(mean(ws.map(w => w.p25)))}</td>
                  <td>{f1(mean(ws.map(w => w.e)))}</td><td>{f1(mean(ws.map(w => w.p90)))}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

function SeasonTab({ s, rules }) {
  if (!s) return <p className="pc-empty">He didn't play that season.</p>;
  return (
    <>
      <Kv items={[["Max", f1(s.avg_max)], ["Avg", f1(s.fp_per_game)], ["GP", s.games], ["Weeks", `${s.weeks_played} / ${s.weeks_in_season}`]]} />
      <div className="pc-two">
        <div>
          <div className="pc-st">Weeks by games</div>
          <table className="pc-tb">
            <thead><tr><th className="l">Games</th><th>Weeks</th><th>Max</th></tr></thead>
            <tbody>{(s.by_games || []).map(b => <tr key={b.games}><td className="l">{b.games}</td><td>{b.weeks}</td><td>{f1(b.avg_max)}</td></tr>)}</tbody>
          </table>
          <div className="pc-st">Max game, average · {s.team}</div>
          <Breakdown bd={s.max_breakdown} rules={rules} />
        </div>
      </div>
    </>
  );
}

function ActualTab({ log, proj, team = false }) {
  const played = (log?.games || []).filter(g => g.fantasy_points != null && !g.dnp);
  if (!played.length) return <p className="pc-empty">No games yet this season.</p>;
  const byWeek = {};
  for (const g of played) (byWeek[g.week] ||= []).push(g);
  const weekRows = Object.entries(byWeek).map(([w, gs]) => ({ week: Number(w), games: gs.length, max: Math.max(...gs.map(g => g.fantasy_points)) }));
  const projByWeek = Object.fromEntries((proj?.weeks || []).map(w => [w.week, w.e]));
  const best = new Set(Object.values(byWeek).map(gs => gs.reduce((a, b) => (b.fantasy_points > a.fantasy_points ? b : a)).game_id));
  const avgMax = mean(weekRows.map(w => w.max)), avg = mean(played.map(g => g.fantasy_points));
  // PROJ MAX = the draft list's number (projections.shown_max: his weeks when he isn't out all week), never the raw column
  const active = (proj?.weeks || []).filter(w => !(w.games && w.plays === 0));
  const shownMax = proj ? (active.length ? mean(active.map(w => w.e_on ?? w.e)) : proj.proj_max) : null;
  return (
    <>
      <Kv items={[["Max", f1(avgMax), proj && f1(shownMax)], ["Avg", f1(avg), proj && f1(proj.proj_avg)], ["GP", played.length], ["Weeks", weekRows.length]]} />
      <div className="pc-two">
        <div>
          <div className="pc-st">Weeks</div>
          <table className="pc-tb weeks">
            <thead><tr><th className="l">Wk</th><th>Games</th><th>Max</th><th>Proj max</th><th>Δ</th></tr></thead>
            <tbody>
              {weekRows.slice(-RECENT).map(w => {
                const p = projByWeek[w.week], dlt = p != null ? w.max - p : null;
                return <tr key={w.week}><td className="l">{w.week}</td><td>{w.games}</td><td>{f1(w.max)}</td><td className="pj">{f1(p)}</td><td className={dlt < 0 ? "neg" : ""}>{dlt == null ? "—" : signed(dlt)}</td></tr>;
              })}
            </tbody>
          </table>
        </div>
        <div>
          <div className="pc-st">Last {RECENT} games</div>
          <div>
            <table className="pc-tb">
              <thead><tr><th className="l">Date</th><th className="l">Opp</th>{team ? <th className="l">Result</th> : <><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>TO</th></>}<th>FPTS</th></tr></thead>
              <tbody>
                {[...played].reverse().slice(0, RECENT).map(g => (
                  <tr key={g.game_id} className={g.week % 2 ? "wk-alt" : ""}>
                    <td className="l">{MD(g.date)}</td><td className="l">{g.home ? "vs" : "@"} {g.opponent}</td>
                    {team ? <td className="l">{g.result}</td> : <><td>{Math.round(g.minutes)}</td><td>{g.pts}</td><td>{g.reb}</td><td>{g.ast}</td><td>{g.stl}</td><td>{g.blk}</td><td>{g.tov}</td></>}
                    <td className={best.has(g.game_id) ? "best" : ""}><span>{f1(g.fantasy_points)}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
}

// "a:b;c:d" → React style object (the frame helpers return CSS text)
const styleObj = css => Object.fromEntries(css.split(";").map(s => s.trim()).filter(Boolean).map(s => {
  const i = s.indexOf(":"); return [s.slice(0, i).trim().replace(/-([a-z])/g, (_, c) => c.toUpperCase()), s.slice(i + 1).trim()];
}));

export default function PlayerCardHost({ initialId = null }) {
  const [id, setId] = useState(initialId);
  const [tab, setTab] = useState("proj");
  const [scenario] = useFantasyScenario();
  const players = useFantasyApi("players");
  const nbaTeams = useFantasyApi("nba-teams");
  const scoring = useFantasyApi("scoring");
  const injuries = useInjuries();
  const settings = useFantasyApi("league/settings");
  const leagueSeason = seasonOf() === TEST_SEASON ? "2025-26" : "2026-27";
  const hist = useJson(id ? `${API}${API_BASE}/players/${encodeURIComponent(id)}/history?scenario=${scenario}` : null);
  // players: the player page's payload, for the header pieces (stats panel, season cloud, wheel) and the tier border
  const page = useJson(id ? `${API}${API_BASE}/players/${encodeURIComponent(id)}/page?scenario=${scenario}` : null);
  const log = useJson(id && tab === "actual" ? `${API}${API_BASE}/entity/${encodeURIComponent(id)}/games?season=${leagueSeason}&scenario=${scenario}` : null);

  useEffect(() => {
    const open = e => { setId(e.detail.id); setTab("proj"); };
    const esc = e => { if (e.key === "Escape") setId(null); };
    window.addEventListener(CARD_EVENT, open);
    window.addEventListener("keydown", esc);
    return () => { window.removeEventListener(CARD_EVENT, open); window.removeEventListener("keydown", esc); };
  }, []);
  // built once per player payload, not on every render (the frame and stats are heavy; 2026-10-17)
  const borderStyle = useMemo(() => (page ? styleObj(popupBorder(page)) : undefined), [page]);
  // phone width read when the card draws (first paint = final layout): a shorter season cloud on phones
  const phone = typeof window !== "undefined" && window.matchMedia("(max-width: 760px)").matches;
  const statsHtml = useMemo(() => (page ? { __html: popupStats(page, phone) } : null), [page, phone]);
  useEffect(() => { if (page) loadFont(ART_FONTS); }, [page]);  // the card art's faces, only once a card opens
  if (!id) return null;

  const p = (players || []).find(x => x.id === id);
  const t = !p && (nbaTeams || []).find(x => x.id === id);
  const e = p ? { ...p, kind: "player" } : t ? { ...t, kind: "nba_team" } : null;
  const [first, last] = e ? nameLines(e) : ["", id];
  const team = e && (e.kind === "player" ? NBA_TEAMS[e.nba_team] : NBA_TEAMS[e.id]);
  const actions = getCardActions();
  const rules = scoring?.rules || [];
  // NBA teams score by the league's team rules (TEAM draft 6): their breakdowns use those parts' labels.
  const teamRules = (scoring?.team?.components || []).map(c => ({ key: c.id, label: c.label, name: c.name }));
  const isTeam = e?.kind === "nba_team";
  const inj = e?.kind === "player" ? injuries[e.id] : null; // current status only
  const proj = hist?.projection || null;
  const season = s => (hist?.seasons || []).find(x => x.season === s) || null;

  return (
    <div className="pc-overlay" onClick={() => setId(null)}>
      <div className="pc-card" role="dialog" aria-modal="true" aria-label={e ? e.name : "Player"} onClick={ev => ev.stopPropagation()}
        style={borderStyle}>
        <div className="pc-head" style={{ "--team": team?.primary || "var(--surface-3)" }}>
          {e?.kind === "player" ? <span className="pc-hs"><Headshot playerId={e.id} tricode={e.nba_team} width={120} height={88} /><InjuryDot inj={inj} /></span>
            : e ? <span className="pc-logo"><NbaTeamSquare tricode={e.id} size={72} /></span> : null}
          <div className="pc-name">
            <b>{first} {last}</b>
            {e?.kind === "player" && <span>{[e.position, e.nba_team].filter(Boolean).join(" · ")}</span>}
            {/* opens in a new tab (2026-10-15): the page you were on — and this card — stay put */}
            {e && <Link className="pc-page" to={entityPath(e.id)} target="_blank" rel="noopener">{isTeam ? "Team page" : "Player page"} →</Link>}
          </div>
          {e?.kind === "player" && page?.hist && <GamesByWeek hist={page.hist} weeks={settings?.weeks} season={leagueSeason} />}
          <div className="pc-acts">
            {actions && e ? actions(e) : e?.team_name ? <span className="pc-own">{e.team_name}{e.slot ? ` · ${e.slot}` : ""}</span> : null}
            <button type="button" className="pc-close" aria-label="Close" onClick={() => setId(null)}>✕</button>
          </div>
        </div>
        {page && <div className="ppg pc-ppg" dangerouslySetInnerHTML={statsHtml} />}
        {page === undefined && <div className="pc-loading" aria-busy="true" />}
        {page && <SeasonMini page={page} />}
        {page && <ScheduleStrip key={id} proj={proj} weeks={settings?.weeks} games={page.glog?.[leagueSeason]} inj={inj} />}
        {injuryKind(inj) && (
          <dl className="pc-inj">
            <dt>Status</dt><dd><b className={`inj-word ${injuryKind(inj)}`}>{injuryWord(inj)}</b>{inj.injury ? ` · ${inj.injury}` : ""}</dd>
            {backText(inj) && <><dt>Expected back</dt><dd>{backText(inj)}</dd></>}
            {inj.reported_at && <><dt>Updated</dt><dd>{ctDateTime(inj.reported_at)}</dd></>}
          </dl>
        )}
        {e && page === null ? ( // players: the header pieces above replace the tabs (the player page holds the rest)
          <>
            <nav className="pc-tabs" role="tablist">
              {TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}
              <span className="pc-gl"><GlossaryButton align="right" terms={["MAX", "AVG", "PROJ MAX", "PROJ AVG", "MAX low / high", "Weeks by games", "FPTS", "Δ", "GP"]} /></span>
            </nav>
            <div className="pc-body">
              {hist === undefined ? <p className="pc-empty">Loading…</p>
                : tab === "actual" ? (log === undefined ? <p className="pc-empty">Loading…</p> : <ActualTab log={log} proj={proj} team={isTeam} />)
                  : tab === "proj" ? <ProjectedTab proj={proj} />
                    : <SeasonTab s={season(tab)} rules={isTeam ? teamRules : rules} />}
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}

