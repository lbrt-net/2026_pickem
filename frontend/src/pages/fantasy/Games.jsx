import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import FantasyShell from "../../components/fantasy/FantasyShell";
import TeamIcon from "../../components/fantasy/TeamIcon";
import { NbaTeamSquare } from "../../components/fantasy/RosterBits";
import { EntityLink } from "../../components/fantasy/links";
import { Seg } from "../../components/fantasy/ListControls";
import { load, useCached } from "../../components/fantasy/cache";
import { NBA_TEAMS } from "../../components/fantasy/nbaTeams";
import { initialLast, minus } from "../../components/fantasy/format";
import { API_BASE, useFantasyApi } from "../../components/fantasy/data";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { API } from "../../utils/helpers";
import "./Games.css";

// NBA Games (2026-12-13, commissioner: "a centralized hub to look at game level performances"). The real NBA games of
// one day or one fantasy week (GET /games, games.py): each game's score and clock, every player's fantasy points in it
// (live games as they stand, refreshed every 30 seconds like Matchup), the owner's icon by his name, and, for owned
// players and NBA teams, the best game of their fantasy week so far underlined (the Game Log's mark: the game that counts). Beside them, the top scorers: the day's best single
// games, or the week's (each player's MAX). Names open the pop-up card.

const TOP_DAY = 15;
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
const wkday = iso => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "short" });
const tipTime = iso => new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
const nick = t => NBA_TEAMS[t]?.nickname || t;
const liveClock = g => {
  const m = /PT(\d+)M([\d.]+)S/.exec(g.clock || "");
  const q = g.period > 4 ? `OT${g.period - 4 > 1 ? g.period - 4 : ""}` : `Q${g.period || 1}`;
  return m ? `${q} ${Number(m[1])}:${String(Math.floor(Number(m[2]))).padStart(2, "0")}` : q;
};

function Owner({ team }) {
  return <span className="ng-own" title={team?.name}>{team && <TeamIcon team={team} size={18} />}</span>;
}

function Status({ g }) {
  if (g.status === "live") return <span className="ng-st live"><i />{liveClock(g)}</span>;
  if (g.status === "final") return <span className="ng-st">{g.status_text || "Final"}</span>;
  if (g.status === "postponed" || g.status === "cancelled") return <span className="ng-st">{g.status === "postponed" ? "Postponed" : "Cancelled"}</span>;
  return <span className="ng-st">{g.tipoff ? tipTime(g.tipoff) : "TBD"}</span>;
}

// one fantasy number: points (underlined when it's his week's best game so far), OUT, or nothing before tip-off
function Pts({ v, best, out, proj }) {
  if (out) return <span className="ng-fp">OUT</span>;
  if (v == null && proj == null) return <span className="ng-fp" />;
  if (v == null) return <span className="ng-fp"><i>{f1(proj)}</i></span>;
  return <span className={`ng-fp${best ? " best" : ""}`}>{f1(v)}</span>;
}

function Side({ g, side, teamsById }) {
  const t = g.teams[side];
  const rows = g.players.filter(p => p.team === t.team);
  return (
    <div className="ng-side">
      <div className="ng-row ng-tm">
        <Owner team={teamsById[t.owner]} />
        <EntityLink id={t.team} name={nick(t.team)} />
        <Pts v={t.fp} best={t.best && t.owner} proj={t.pace} />
      </div>
      {rows.map(p => (
        <div key={p.id} className="ng-row">
          <Owner team={teamsById[p.owner]} />
          <EntityLink id={p.id} name={initialLast(p.name)} />
          <Pts v={p.fp} best={p.best && p.owner} out={p.out} />
        </div>
      ))}
    </div>
  );
}

function GameCard({ g, teamsById }) {
  const [a, h] = g.teams;
  const on = g.status === "live" || g.status === "final";
  return (
    <section className={`ng-card${g.status === "live" ? " live" : ""}`}>
      <header className="ng-head">
        <span className="ng-team"><NbaTeamSquare tricode={a.team} size={30} /><b>{a.team}</b></span>
        <span className="ng-score">{on ? a.score : ""}</span>
        <Status g={g} />
        <span className="ng-score">{on ? h.score : ""}</span>
        <span className="ng-team r"><b>{h.team}</b><NbaTeamSquare tricode={h.team} size={30} /></span>
      </header>
      <div className="ng-body">
        <Side g={g} side={0} teamsById={teamsById} />
        <Side g={g} side={1} teamsById={teamsById} />
      </div>
    </section>
  );
}

// the week: one line per game, by day; the day's heading opens that day
function WeekList({ games, onDay }) {
  const days = [];
  for (const g of games) {
    if (!days.length || days[days.length - 1].date !== g.date) days.push({ date: g.date, games: [] });
    days[days.length - 1].games.push(g);
  }
  return (
    <div className="ng-week">
      {days.map(d => (
        <section key={d.date} className="ng-wday">
          <button type="button" className="ng-wday-h" onClick={() => onDay(d.date)}>{dayLong(d.date)} ›</button>
          {d.games.map(g => {
            const [a, h] = g.teams;
            const on = g.status === "live" || g.status === "final";
            const top = g.players.find(p => p.fp != null);
            return (
              <div key={g.id} className={`ng-wrow${g.status === "live" ? " live" : ""}`}>
                <span className="ng-wteams">
                  <NbaTeamSquare tricode={a.team} size={22} /><b>{a.team}</b><span className="ng-wsc">{on ? a.score : ""}</span>
                  <span className="ng-wsc">{on ? h.score : ""}</span><b>{h.team}</b><NbaTeamSquare tricode={h.team} size={22} />
                </span>
                <Status g={g} />
                <span className="ng-wtop">{top && <><EntityLink id={top.id} name={initialLast(top.name)} /><span className={`ng-fp${top.best && top.owner ? " best" : ""}`}>{f1(top.fp)}</span></>}</span>
              </div>
            );
          })}
        </section>
      ))}
    </div>
  );
}

function TopList({ rows, teamsById, week }) {
  return (
    <aside className="ng-top">
      <h2 className="ng-h">Top scorers</h2>
      <ol>
        {rows.map((r, i) => (
          <li key={r.id} className={r.live ? "live" : ""}>
            <span className="ng-rk">{i + 1}</span>
            <Owner team={teamsById[r.owner]} />
            <span className="ng-who">
              <EntityLink id={r.id} name={initialLast(r.name)} />
              <small>{week ? `${wkday(r.date)} ` : ""}{r.home ? "vs" : "@"} {r.opp}{r.pts != null ? ` · ${r.pts} PTS · ${r.reb} REB · ${r.ast} AST` : ""}</small>
            </span>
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
  const weekParam = params.get("week");
  const dayParam = params.get("day");
  const mode = weekParam ? "week" : "day";
  const q = new URLSearchParams({ scenario, ...(weekParam ? { week: weekParam } : dayParam ? { day: dayParam } : {}) });
  const url = `${API}${API_BASE}/games?${q}`;
  const data = useCached(url);
  const teams = useFantasyApi("teams");
  const teamsById = useMemo(() => Object.fromEntries((teams || []).map(t => [t.id, t])), [teams]);

  const today = data?.today || centralToday();
  const day = dayParam || (mode === "day" ? data?.date || today : null);
  // the season's weeks (the league settings, already loaded for the pop-up), so switching works while the next day loads
  const settings = useFantasyApi("league/settings");
  const weeks = settings?.weeks || data?.weeks || [];
  const weekNo = weekParam ? Number(weekParam) : data?.week?.week;
  const wIdx = weeks.findIndex(w => w.week === weekNo);
  const first = weeks[0]?.start, last = weeks[weeks.length - 1]?.end;
  const nowWeek = weeks.find(w => w.start <= today && today <= w.end);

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

  const go = next => setParams(next, { replace: false });
  const weekOf = d => weeks.find(w => w.start <= d && d <= w.end);
  const setMode = m => {
    if (m === "week") go({ week: String((weekOf(day || today) || nowWeek || weeks[0])?.week ?? "") });
    else {  // the week's today if it's in it, else its first day
      const w = weeks.find(x => x.week === weekNo);
      go({ day: w && !(w.start <= today && today <= w.end) ? w.start : today });
    }
  };
  const step = d => {
    if (mode === "day") go({ day: shiftDay(day, d) });
    else if (weeks[wIdx + d]) go({ week: String(weeks[wIdx + d].week) });
  };
  const canBack = mode === "day" ? !first || day > first : wIdx > 0;
  const canFwd = mode === "day" ? !last || day < last : wIdx >= 0 && wIdx < weeks.length - 1;
  const isNow = mode === "day" ? day === today : data?.week && data.week.start <= today && today <= data.week.end;
  const label = mode === "day" ? dayLong(day) : data?.week ? `${data.week.label} · ${md(data.week.start)} – ${md(data.week.end)}` : `Week ${weekParam}`;

  const games = useMemo(() => data?.games || [], [data]);
  const [zone, setZone] = useState("games"); // phones: one zone at a time (DESIGN.md "Phones")
  const top = useMemo(() => {
    if (mode === "week") return data?.week_top || [];
    const rows = [];
    for (const g of games) {
      for (const p of g.players) {
        if (p.fp == null) continue;
        const home = p.team === g.teams[1].team;
        rows.push({ ...p, date: g.date, opp: g.teams[home ? 0 : 1].team, home, live: g.status === "live" });
      }
    }
    return rows.sort((a, b) => b.fp - a.fp).slice(0, TOP_DAY);
  }, [mode, data, games]);

  return (
    <FantasyShell title="NBA Games" wide>
      <div className="ng-bar">
        <Seg kind="tabs" options={[["day", "Day"], ["week", "Week"]]} value={mode} onChange={setMode} />
        <span className="ng-step">
          <button type="button" className="ng-arrow" aria-label={mode === "day" ? "Day before" : "Week before"} disabled={!canBack} onClick={() => step(-1)}>‹</button>
          <span className="ng-when">{label}</span>
          <button type="button" className="ng-arrow" aria-label={mode === "day" ? "Day after" : "Week after"} disabled={!canFwd} onClick={() => step(1)}>›</button>
        </span>
        <button type="button" className="ng-today" disabled={isNow} onClick={() => go(mode === "day" ? { day: today } : { week: String(nowWeek?.week ?? "") })}>{mode === "day" ? "Today" : "This week"}</button>
      </div>
      <div className="ng-zones"><Seg options={[["games", "Games"], ["top", "Top scorers"]]} value={zone} onChange={setZone} /></div>
      <div className="ng-main" data-zone={zone}>
        <div className="ng-games">
          {data === undefined ? <div className="ng-wait" />
            : data === null ? <p className="ng-none">Couldn’t load the games.</p>
              : !games.length ? <p className="ng-none">No games {mode === "day" ? `on ${dayShort(day)}` : "this week"}.</p>
                : mode === "day" ? <div className="ng-grid">{games.map(g => <GameCard key={g.id} g={g} teamsById={teamsById} />)}</div>
                  : <WeekList games={games} onDay={d => go({ day: d })} />}
        </div>
        <TopList rows={top} teamsById={teamsById} week={mode === "week"} />
      </div>
    </FantasyShell>
  );
}
