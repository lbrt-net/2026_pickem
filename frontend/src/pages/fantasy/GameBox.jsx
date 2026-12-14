import { useEffect, useMemo } from "react";
import { Link, useParams } from "react-router-dom";
import FantasyShell from "../../components/fantasy/FantasyShell";
import { NbaTeamSquare } from "../../components/fantasy/RosterBits";
import { Owner, Pic, ScoreStrip } from "../../components/fantasy/GameBits";
import { EntityLink } from "../../components/fantasy/links";
import { load, useCached } from "../../components/fantasy/cache";
import { NBA_TEAMS } from "../../components/fantasy/nbaTeams";
import { minus } from "../../components/fantasy/format";
import { API_BASE, base, useFantasyApi } from "../../components/fantasy/data";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { API } from "../../utils/helpers";
import "./Games.css";

// One NBA game's fantasy box score (commissioner, 2026-12-13; opened from a game on the NBA Games page): per team, the
// NBA team's own fantasy points (TM) and every player listed — minutes, the box line, fantasy points (underlined when
// it's an owned player's best game of the fantasy week so far), his owner; DNPs with the reason. Live games refresh
// every 30 seconds. GET /games/{id} (games.game).

const f1 = v => minus((Math.round(v * 10) / 10).toFixed(1));
const dayLong = iso => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" });
const STATS = [["min", "MIN"], ["pts", "PTS"], ["reb", "REB"], ["ast", "AST"], ["stl", "STL"], ["blk", "BLK"], ["tov", "TO"]];

function TeamTable({ side, teamsById }) {
  const t = NBA_TEAMS[side.team];
  return (
    <section className="gb-team">
      <div className="gb-scroll">
        <table className="gb-table">
          <thead>
            <tr>
              <th className="gb-name">{t ? `${t.city} ${t.nickname}` : side.team}</th>
              <th className="gb-own" />
              <th>FP</th>
              {STATS.map(([k, l]) => <th key={k}>{l}</th>)}
            </tr>
          </thead>
          <tbody>
            <tr className="gb-tm">
              <td className="gb-name"><span className="gb-who"><NbaTeamSquare tricode={side.team} size={26} /><EntityLink id={side.team} name="Team" /></span></td>
              <td className="gb-own"><Owner team={teamsById[side.owner]} /></td>
              <td className={`gb-fp${side.best && side.owner ? " best" : ""}`}>{side.fp != null ? f1(side.fp) : side.pace != null ? <i>{f1(side.pace)}</i> : ""}</td>
              {STATS.map(([k]) => <td key={k} />)}
            </tr>
            {side.players.map(p => (
              <tr key={p.id}>
                <td className="gb-name"><span className="gb-who"><Pic id={p.id} team={side.team} w={36} h={26} /><EntityLink id={p.id} name={p.name} /></span></td>
                <td className="gb-own"><Owner team={teamsById[p.owner]} /></td>
                <td className={`gb-fp${p.best && p.owner ? " best" : ""}`}>{p.fp != null ? f1(p.fp) : ""}</td>
                {p.min == null
                  ? <td className="gb-dnp" colSpan={STATS.length}>{p.dnp || ""}</td>
                  : STATS.map(([k]) => <td key={k}>{p[k] ?? ""}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function GameBox() {
  const { gameId } = useParams();
  const [scenario] = useFantasyScenario();
  const url = `${API}${API_BASE}/games/${gameId}?scenario=${scenario}`;
  const g = useCached(url);
  const teams = useFantasyApi("teams");
  const teamsById = useMemo(() => Object.fromEntries((teams || []).map(t => [t.id, t])), [teams]);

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
            <div className="gb">
              <Link className="gb-back" to={`${base()}/games?day=${g.date}`}>‹ {dayLong(g.date)}</Link>
              <div className={`ng-card gb-strip${g.status === "live" ? " live" : ""}`}><ScoreStrip g={g} size={40} /></div>
              {g.teams.map(side => <TeamTable key={side.team} side={side} teamsById={teamsById} />)}
            </div>
          )}
    </FantasyShell>
  );
}
