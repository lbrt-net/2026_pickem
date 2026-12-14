import { useEffect, useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import FantasyShell from "../../components/fantasy/FantasyShell";
import { Owner, Pic, ScoreStrip } from "../../components/fantasy/GameBits";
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
// Paging the day moves both.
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
          <div key={t.team} className="ng-col">
            {[0, 1, 2].map(i => {
              const p = (t.top || [])[i];
              return p ? (
                <div key={p.id} className="ng-row">
                  <Pic id={p.id} team={p.team} w={30} h={22} />
                  <EntityLink id={p.id} name={initialLast(p.name)} />
                  <Owner team={teamsById[p.owner]} />
                  <span className={`ng-fp${p.best && p.owner ? " best" : ""}`}>{f1(p.fp)}</span>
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
          <li key={r.id} className={`ng-lrow${mode === "week" ? " wk" : ""}${r.live ? " live" : ""}${i >= ONE_STACK_TOP ? " ng-more" : ""}`}>
            <span className="ng-rk">{i + 1}</span>
            <Pic id={r.id} team={r.team} w={36} h={26} />
            <span className="ng-who">
              <EntityLink id={r.id} name={initialLast(r.name)} />
              <small>{r.home ? "vs" : "@"} {r.opp} · {dayShort(r.date)}</small>
            </span>
            <Owner team={teamsById[r.owner]} />
            {mode === "week" && <span className="ng-gp">{r.gp}</span>}
            <span className="ng-fp">{f1(r.fp)}</span>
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
  const mode = params.get("top") === "week" ? "week" : "day";
  const url = `${API}${API_BASE}/games?${new URLSearchParams({ scenario, ...(dayParam ? { day: dayParam } : {}) })}`;
  const data = useCached(url);
  const teams = useFantasyApi("teams");
  const teamsById = useMemo(() => Object.fromEntries((teams || []).map(t => [t.id, t])), [teams]);
  const settings = useFantasyApi("league/settings");
  const weeks = settings?.weeks || data?.weeks || [];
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
  const wk = data?.week;
  const span = mode === "week" ? (wk ? `${wk.label} · ${md(wk.start)} – ${md(wk.end)}` : "") : dayShort(day);

  return (
    <FantasyShell title="NBA Games" wide>
      <div className="ng-bar">
        <span className="ng-step">
          <button type="button" className="ng-arrow" aria-label="Day before" disabled={!!first && day <= first} onClick={() => go(shiftDay(day, -1))}>‹</button>
          <span className="ng-when">{dayLong(day)}</span>
          <button type="button" className="ng-arrow" aria-label="Day after" disabled={!!last && day >= last} onClick={() => go(shiftDay(day, 1))}>›</button>
        </span>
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
