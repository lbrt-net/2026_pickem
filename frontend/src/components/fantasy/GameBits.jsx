import TeamIcon from "./TeamIcon";
import { NbaTeamSquare } from "./RosterBits";
import { NBA_TEAMS } from "./nbaTeams";
import { headshotSmall } from "./media";

// Pieces shared by the NBA Games page and a game's box score page (pages/fantasy/Games.jsx, GameBox.jsx; styles in
// Games.css).

const tipTime = iso => new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
const liveClock = g => {
  const m = /PT(\d+)M([\d.]+)S/.exec(g.clock || "");
  const q = g.period > 4 ? `OT${g.period - 4 > 1 ? g.period - 4 : ""}` : `Q${g.period || 1}`;
  return m ? `${q} ${Number(m[1])}:${String(Math.floor(Number(m[2]))).padStart(2, "0")}` : q;
};

// a player's picture: the NBA's cutout on a soft glow of his team's color, bottom-aligned
export function Pic({ id, team, w = 40, h = 29 }) {
  const color = NBA_TEAMS[team]?.primary || "var(--surface-3)";
  return (
    <span className="ng-pic" style={{ width: w, height: h }}>
      <span aria-hidden="true" style={{ background: `radial-gradient(ellipse at 50% 100%, ${color} 0%, transparent 70%)` }} />
      <img src={headshotSmall(id)} alt="" loading="lazy" width={w} height={h} />
    </span>
  );
}

// the owner: his fantasy team's icon and abbreviation (nothing for a free agent)
export function Owner({ team }) {
  return <span className="ng-own" title={team?.name}>{team && <><TeamIcon team={team} size={16} /><span>{team.abbreviation}</span></>}</span>;
}

export function Status({ g }) {
  if (g.status === "live") return <span className="ng-st live"><i />{liveClock(g)}</span>;
  if (g.status === "final") return <span className="ng-st">{g.status_text || "Final"}</span>;
  if (g.status === "postponed" || g.status === "cancelled") return <span className="ng-st">{g.status === "postponed" ? "Postponed" : "Cancelled"}</span>;
  return <span className="ng-st">{g.tipoff ? tipTime(g.tipoff) : "TBD"}</span>;
}

// the score strip; `box` = the game's box score link, under the status (NBA Games cards)
export function ScoreStrip({ g, size = 30, box = null }) {
  const [a, h] = g.teams;
  const on = g.status === "live" || g.status === "final";
  return (
    <header className="ng-head">
      <span className="ng-team"><NbaTeamSquare tricode={a.team} size={size} /><b>{a.team}</b></span>
      <span className="ng-score">{on ? a.score : ""}</span>
      <span className="ng-mid"><Status g={g} />{box}</span>
      <span className="ng-score">{on ? h.score : ""}</span>
      <span className="ng-team r"><b>{h.team}</b><NbaTeamSquare tricode={h.team} size={size} /></span>
    </header>
  );
}

