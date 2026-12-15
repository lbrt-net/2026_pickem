import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import FantasyShell from "../../components/fantasy/FantasyShell";
import { Owner, Pic, ScoreStrip } from "../../components/fantasy/GameBits";
import { NbaTeamSquare } from "../../components/fantasy/RosterBits";
import { NBA_TEAMS, tone } from "../../components/fantasy/nbaTeams";
import { EntityLink } from "../../components/fantasy/links";
import { Seg } from "../../components/fantasy/ListControls";
import { load, useCached } from "../../components/fantasy/cache";
import { initialLast, minus } from "../../components/fantasy/format";
import { API_BASE, base, useFantasyApi } from "../../components/fantasy/data";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { API } from "../../utils/helpers";
import "./Games.css";

// NBA Games, version 1 (commissioner, 2026-12-13): one day at a time. Each real NBA game with each team's top 3 fantasy scorers
// (live games as they stand, refreshed every 30 seconds like Matchup) and a link to the game's own page (GameBox.jsx,
// the fantasy box score). Beside them the leaders, Daily (that day) or Weekly (the fantasy week that day is in, each
// player's MAX): who he did it against, the date, his owner, fantasy points; Weekly also games played that week (GP).
// Paging the day moves both. 2026-12-14 (commissioner): the week and the day are each their own row with their own
// arrows (week ‹ › = 7 days back / forward; day ‹ › = 1 day, which may stay in the same week), and a calendar to pick
// any date, each date showing its number of games (none = faded); the day picked sets the week.
// Pictures are the players' and NBA teams'; an owner is his fantasy team's abbreviation and icon. GET /games (games.py).

const f1 = v => minus((Math.round(v * 10) / 10).toFixed(1));
const centralToday = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Chicago" });
const shiftDay = (iso, d) => {
  const t = new Date(`${iso}T12:00:00Z`);
  t.setUTCDate(t.getUTCDate() + d);
  return t.toISOString().slice(0, 10);
};
const dayLong = iso => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" });
const dayShort = iso => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
const md = iso => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
// a game: the score strip, then each team's top 3 — away left, home right at every width (a narrow card tightens its rows,
// Games.css @container) — always 3 rows a team, so every card is the same size; "Box score ›" at the bottom
// (commissioner, 2026-12-13)
function GameCard({ g, teamsById }) {
  return (
    <section className={`ng-card${g.status === "live" ? " live" : ""}`}>
      <ScoreStrip g={g} size={26} />
      <div className="ng-body">
        {g.teams.map(t => (
          <div key={t.team} className="ng-col" style={{ "--c": tone(t.team) }}>
            {[0, 1, 2].map(i => {
              const p = (t.top || [])[i];
              return p ? (
                <div key={p.id} className="ng-row">
                  <Face r={p} w={30} h={22} />
                  <EntityLink id={p.id} name={rowName(p)} />
                  <Owner team={teamsById[p.owner]} />
                  <span className={`ng-fp${p.best && p.owner ? " best" : ""}`}>{fpText(p)}</span>
                </div>
              ) : <div key={`e${i}`} className="ng-row" />;
            })}
          </div>
        ))}
      </div>
      <Link className="ng-all" to={`${base()}/games/${g.id}`}>Box score ›</Link>
    </section>
  );
}

// the calendar: one month, Monday first (fantasy weeks run Mon–Sun); each date its number of NBA games; dates with
// none, or outside the league's season, faded and not clickable; the day shown marked
function Calendar({ day, counts, first, last, onPick }) {
  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState(day.slice(0, 7));
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = e => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    const esc = e => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  const [y, m] = month.split("-").map(Number);
  const lead = (new Date(Date.UTC(y, m - 1, 1)).getUTCDay() + 6) % 7;
  const n = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const iso = d => `${month}-${String(d).padStart(2, "0")}`;
  const step = k => { const t = new Date(Date.UTC(y, m - 1 + k, 1)); setMonth(t.toISOString().slice(0, 7)); };
  const title = new Date(Date.UTC(y, m - 1, 15)).toLocaleDateString(undefined, { month: "long", year: "numeric", timeZone: "UTC" });
  return (
    <span className="ng-cal" ref={box}>
      <button type="button" className="ng-arrow ng-calbtn" aria-label="Pick a date" aria-expanded={open}
        onClick={() => { setMonth(day.slice(0, 7)); setOpen(o => !o); }}>
        <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="1.5" y="3" width="13" height="11.5" rx="1" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M1.5 6.5h13M5 1.5v3M11 1.5v3" stroke="currentColor" strokeWidth="1.5" /></svg>
      </button>
      {open && (
        <div className="ng-cal-pop" role="dialog" aria-label="Pick a date">
          <div className="ng-cal-h">
            <button type="button" className="ng-arrow" aria-label="Month before" disabled={!!first && `${month}-01` <= first} onClick={() => step(-1)}>‹</button>
            <b>{title}</b>
            <button type="button" className="ng-arrow" aria-label="Month after" disabled={!!last && iso(n) >= last} onClick={() => step(1)}>›</button>
          </div>
          <div className="ng-cal-r ng-cal-wds">{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(d => <span key={d} className="ng-cal-wd">{d}</span>)}</div>
          {Array.from({ length: Math.ceil((lead + n) / 7) }, (_, r) => {
            const days = Array.from({ length: 7 }, (_, k) => r * 7 + k - lead + 1).map(x => (x >= 1 && x <= n ? x : null));
            return (
              <div key={r} className="ng-cal-r">
                {days.map((x, k) => {
                  if (!x) return <span key={`b${k}`} />;
                  const d = iso(x), c = counts?.[d] || 0;
                  const out = (first && d < first) || (last && d > last);
                  return (
                    <button key={d} type="button" className={`ng-cal-d${c && !out ? "" : " none"}${d === day ? " on" : ""}`} disabled={!c || out}
                      aria-label={`${dayLong(d)}: ${c} ${c === 1 ? "game" : "games"}`} onClick={() => { setOpen(false); onPick(d); }}>
                      <span>{x}</span>{c > 0 && !out && <b>{c}</b>}
                    </button>
                  );
                })}
              </div>
            );
          })}
        </div>
      )}
    </span>
  );
}

// a row's picture and name: a player's headshot + "J. Tatum", or an NBA team's logo + "Celtics" (teams count like
// players in a game's top 3 and the leaders, 2026-12-14); an NBA team shows from the 4th quarter, its projected end in italics until final (2026-12-14)
const isTeam = r => r?.kind === "nba_team";
const Face = ({ r, w, h }) => (isTeam(r) ? <span className="ng-tlogo" style={{ width: w, height: h }}><NbaTeamSquare tricode={r.team} size={h - 2} /></span>
  : <Pic id={r.id} team={r.team} w={w} h={h} />);
const rowName = r => (isTeam(r) ? NBA_TEAMS[r.team]?.nickname || r.team : initialLast(r.name));
const fpText = r => (r.pace ? <i>{f1(r.fp)}</i> : f1(r.fp));

const ONE_STACK_TOP = 5;  // leaders shown when everything is one column (the rest: .ng-more, hidden by Games.css)

function Leaders({ rows, teamsById, mode, onMode, span }) {
  return (
    <aside className="ng-top">
      <div className="ng-top-h">
        <Seg options={[["day", "Daily"], ["week", "Weekly"]]} value={mode} onChange={onMode} />
        <span className="ng-span">{span}</span>
      </div>
      <div className={`ng-lrow ng-lhead${mode === "week" ? " wk" : ""}`}><span /><span /><span /><span />{mode === "week" && <span>GP</span>}<span>FP</span></div>
      <ol>
        {rows.map((r, i) => (
          <li key={`${r.id}-${r.game_id}`} style={{ "--c": tone(r.team) }} className={`ng-lrow${mode === "week" ? " wk" : ""}${r.live ? " live" : ""}${i >= ONE_STACK_TOP ? " ng-more" : ""}`}>
            <span className="ng-rk">{i + 1}</span>
            <Face r={r} w={36} h={26} />
            <span className="ng-who">
              <EntityLink id={r.id} name={rowName(r)} />
              <small>{r.home ? "vs" : "@"} {r.opp} · {dayShort(r.date)}</small>
            </span>
            <Owner team={teamsById[r.owner]} />
            {mode === "week" && <span className="ng-gp">{r.gp}</span>}
            <span className="ng-fp">{fpText(r)}</span>
          </li>
        ))}
      </ol>
    </aside>
  );
}

export default function Games() {
  const [scenario] = useFantasyScenario();
  const [params, setParams] = useSearchParams();
  const dayParam = params.get("day");
  const mode = params.get("top") === "week" ? "week" : "day";  // the leaders: Daily / Weekly
  const url = `${API}${API_BASE}/games?${new URLSearchParams({ scenario, ...(dayParam ? { day: dayParam } : {}) })}`;
  const data = useCached(url);
  const teams = useFantasyApi("teams");
  const teamsById = useMemo(() => Object.fromEntries((teams || []).map(t => [t.id, t])), [teams]);
  const settings = useFantasyApi("league/settings");
  const weeks = settings?.weeks || data?.weeks || [];
  // the calendar's counts are the same in every answer: keep the last ones while the next day loads
  const [counts, setCounts] = useState(null);
  if (data?.counts && data.counts !== counts) setCounts(data.counts);
  const first = weeks[0]?.start, last = weeks[weeks.length - 1]?.end;

  const today = data?.today || centralToday();
  const day = dayParam || data?.date || today;

  // A game on (or past its tip time and not final): refresh every 30 seconds while the tab is open (the live pull runs
  // every 30); coming back to the tab refreshes at once.
  const live = (data?.games || []).some(g => g.status === "live" || (g.status === "scheduled" && g.tipoff && new Date(g.tipoff) <= new Date()));
  useEffect(() => {
    if (!live) return undefined;
    const tick = () => { if (document.visibilityState === "visible") load(url, true); };
    const t = setInterval(tick, 30000);
    document.addEventListener("visibilitychange", tick);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", tick); };
  }, [live, url]);

  const go = (d, m = mode) => setParams({ ...(d ? { day: d } : {}), ...(m === "week" ? { top: "week" } : {}) }, { replace: false });
  const games = data?.games || [];
  // the week row: the fantasy week the day is in (the league's weeks, so it doesn't wait for the games)
  const wk = weeks.find(w => w.start <= day && day <= w.end) || data?.week || null;
  const weekText = w => (w ? `${w.label || `Week ${w.week}`} · ${md(w.start)} – ${md(w.end)}` : "");
  const span = mode === "week" ? weekText(wk) : dayShort(day);
  const inSeason = d => (!first || d >= first) && (!last || d <= last);
  const step = n => (inSeason(shiftDay(day, n)) ? shiftDay(day, n) : null);

  return (
    <FantasyShell title="NBA Games" wide>
      <div className="ng-bar">
        <div className="ng-rows">
          <span className="ng-step">
            <button type="button" className="ng-arrow" aria-label="Week before" disabled={!step(-7)} onClick={() => go(step(-7))}>‹</button>
            <span className="ng-when">{weekText(wk)}</span>
            <button type="button" className="ng-arrow" aria-label="Week after" disabled={!step(7)} onClick={() => go(step(7))}>›</button>
          </span>
          <span className="ng-step">
            <button type="button" className="ng-arrow" aria-label="Day before" disabled={!step(-1)} onClick={() => go(step(-1))}>‹</button>
            <span className="ng-when">{dayLong(day)}</span>
            <button type="button" className="ng-arrow" aria-label="Day after" disabled={!step(1)} onClick={() => go(step(1))}>›</button>
          </span>
        </div>
        <Calendar day={day} counts={counts} first={first} last={last} onPick={d => go(d)} />
        <button type="button" className="ng-today" disabled={day === today} onClick={() => go(today)}>Today</button>
      </div>
      {/* room goes to the leaders first (commissioner, 2026-12-13): one column = leaders (top 5) over the games; then
          one column of games beside the leaders (top 10); then two columns of games beside them (Games.css @container) */}
      <div className="ng-wrap">
      <div className="ng-main">
        <div className="ng-games">
          {data === undefined ? <div className="ng-wait" />
            : data === null ? <p className="ng-none">Couldn’t load the games.</p>
              : !games.length ? <p className="ng-none">No games on {dayShort(day)}.</p>
                : <div className="ng-grid">{games.map(g => <GameCard key={g.id} g={g} teamsById={teamsById} />)}</div>}
        </div>
        <Leaders rows={(mode === "week" ? data?.week_top : data?.day_top) || []} teamsById={teamsById} mode={mode}
          onMode={m => go(dayParam, m)} span={span} />
      </div>
      </div>
    </FantasyShell>
  );
}
