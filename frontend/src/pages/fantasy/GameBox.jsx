import { useEffect, useMemo } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import FantasyShell from "../../components/fantasy/FantasyShell";
import { NbaTeamSquare } from "../../components/fantasy/RosterBits";
import { Owner, Pic, ScoreStrip } from "../../components/fantasy/GameBits";
import { EntityLink } from "../../components/fantasy/links";
import { Seg } from "../../components/fantasy/ListControls";
import { load, useCached } from "../../components/fantasy/cache";
import { NBA_TEAMS } from "../../components/fantasy/nbaTeams";
import { minus } from "../../components/fantasy/format";
import { API_BASE, base, useFantasyApi } from "../../components/fantasy/data";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { API } from "../../utils/helpers";
import "./Games.css";

// One NBA game's fantasy box score (commissioner, 2026-12-13; opened from a game on the NBA Games page), one team at a
// time (the toggle; ?team=): the NBA team's own fantasy points by its scoring parts, in its own table; then every
// player who dressed — fantasy points, minutes, and his fantasy points by category (the player page's game log order),
// FP underlined when it's an owned player's best game of the fantasy week so far, his owner; a coach's-decision DNP
// stays a row; players not in the game at all (inactive, didn't dress, not with the team) are one short list under the
// table. Live games refresh every 30 seconds. GET /games/{id} (games.game).

const f1 = v => minus((Math.round(v * 10) / 10).toFixed(1));
const c1 = v => (v ? f1(v) : "");  // a category that scored nothing stays blank
const dayLong = iso => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" });
const teamName = t => (NBA_TEAMS[t] ? `${NBA_TEAMS[t].city} ${NBA_TEAMS[t].nickname}` : t);

// one table, so the Team row's owner and FP sit under the players' (commissioner, 2026-12-13): the team block (its own
// header: its scoring parts) over the players block (header: MIN and the categories)
function BoxTable({ side, cats, teamCats, teamsById }) {
  const width = Math.max(teamCats.length, cats.length + 1);  // columns after FP
  const fill = n => (n > 0 ? <td colSpan={n} /> : null);
  const fillH = n => (n > 0 ? <th colSpan={n} /> : null);
  const groups = cats.reduce((acc, c) => {
    const last = acc.at(-1);
    if (last && last.name === c.group) last.n += 1; else acc.push({ name: c.group, n: 1 });
    return acc;
  }, []);
  const first = new Set(cats.filter((c, i) => i && c.group !== cats[i - 1].group).map(c => c.id));
  return (
    <section className="gb-team">
      <div className="gb-scroll">
        <table className="gb-table">
          <tbody className="gb-tblock">
            <tr className="gb-h">
              <th className="gb-name">{teamName(side.team)}</th>
              <th className="gb-own" />
              <th className="gb-fp">FP</th>
              {teamCats.map(c => <th key={c.id}>{c.label}</th>)}
              {fillH(width - teamCats.length)}
            </tr>
            <tr className="gb-tm">
              <td className="gb-name"><span className="gb-who"><NbaTeamSquare tricode={side.team} size={26} /><EntityLink id={side.team} name="Team" /></span></td>
              <td className="gb-own"><Owner team={teamsById[side.owner]} /></td>
              <td className={`gb-fp${side.best && side.owner ? " best" : ""}`}>{side.fp != null ? (side.proj ? <i>{f1(side.fp)}</i> : f1(side.fp)) : side.pace != null ? <i>{f1(side.pace)}</i> : ""}</td>
              {teamCats.map(c => <td key={c.id}>{side.cat ? c1(side.cat[c.id]) : ""}</td>)}
              {fill(width - teamCats.length)}
            </tr>
          </tbody>
          <tbody>
            <tr className="gb-h gb-groups">
              <th className="gb-name" /><th className="gb-own" /><th className="gb-fp" /><th />
              {groups.map((x, i) => <th key={i} className={i ? "gb-g" : ""} colSpan={x.n}>{x.name || ""}</th>)}
              {fillH(width - cats.length - 1)}
            </tr>
            <tr className="gb-h">
              <th className="gb-name">Players</th>
              <th className="gb-own" />
              <th className="gb-fp">FP</th>
              <th>MIN</th>
              {cats.map(c => <th key={c.id} className={first.has(c.id) ? "gb-g" : ""}>{c.label}</th>)}
              {fillH(width - cats.length - 1)}
            </tr>
            {side.players.map(p => (
              <tr key={p.id}>
                <td className="gb-name"><span className="gb-who"><Pic id={p.id} team={side.team} w={36} h={26} /><EntityLink id={p.id} name={p.name} /></span></td>
                <td className="gb-own"><Owner team={teamsById[p.owner]} /></td>
                <td className={`gb-fp${p.best && p.owner ? " best" : ""}`}>{p.fp != null ? f1(p.fp) : ""}</td>
                {p.min == null
                  ? <td className="gb-dnp" colSpan={width}>{p.dnp || ""}</td>
                  : <>
                    <td>{p.min}</td>
                    {cats.map(c => <td key={c.id} className={first.has(c.id) ? "gb-g" : ""}>{c1(p.cat?.[c.id])}</td>)}
                    {fill(width - cats.length - 1)}
                  </>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {side.out.length > 0 && (
        <div className="gb-out">
          <b>Inactive</b>
          {side.out.map(p => (
            <span key={p.id} className="gb-o">
              <EntityLink id={p.id} name={p.name} />
              <span>{p.why}</span>
              {p.owner && <Owner team={teamsById[p.owner]} />}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}

export default function GameBox() {
  const { gameId } = useParams();
  const [scenario] = useFantasyScenario();
  const [params, setParams] = useSearchParams();
  const url = `${API}${API_BASE}/games/${gameId}?scenario=${scenario}`;
  const g = useCached(url);
  const teams = useFantasyApi("teams");
  const teamsById = useMemo(() => Object.fromEntries((teams || []).map(t => [t.id, t])), [teams]);

  const side = g ? (g.teams.find(t => t.team === params.get("team")) || g.teams[0]) : null;  // away first by default
  const live = !!g && (g.status === "live" || (g.status === "scheduled" && g.tipoff && new Date(g.tipoff) <= new Date()));
  useEffect(() => {
    if (!live) return undefined;
    const tick = () => { if (document.visibilityState === "visible") load(url, true); };
    const t = setInterval(tick, 30000);
    document.addEventListener("visibilitychange", tick);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", tick); };
  }, [live, url]);

  return (
    <FantasyShell title="NBA Games" wide>
      {g === undefined ? <div className="ng-wait" />
        : g === null ? <p className="ng-none">Couldn’t load this game.</p>
          : (
            <div className="gb-page">
              <Link className="gb-back" to={`${base()}/games?day=${g.date}`}>‹ {dayLong(g.date)}</Link>
              <div className={`ng-card gb-strip${g.status === "live" ? " live" : ""}`}><ScoreStrip g={g} size={40} /></div>
              <div className="gb-pick">
                <Seg options={g.teams.map(t => [t.team, <span key={t.team} className="gb-tg"><NbaTeamSquare tricode={t.team} size={20} />{teamName(t.team)}</span>])}
                  value={side.team} onChange={t => setParams(p => { const n = new URLSearchParams(p); n.set("team", t); return n; }, { replace: true })} />
              </div>
              <BoxTable side={side} cats={g.cats} teamCats={g.team_cats} teamsById={teamsById} />
            </div>
          )}
    </FantasyShell>
  );
}
