import { useEffect, useMemo, useState } from "react";
import MainNav from "../../components/shared/MainNav";
import { API } from "../../utils/helpers";
import { useLeague, leagueQ, seasonLabel } from "./statsLeague";
import StatsNav, { ShootingTabs } from "./StatsNav";
import { TableFilter, Pager, TeamChip } from "./StatsControls";
import { teamEdge } from "./teamEdge";
import { makeShade } from "./shade";
import { matches } from "./statsMatch";
import "./Shooting.css";
import { signed } from "../../utils/numbers";

// Shooting: the 300 biggest shot-takers this season, scored against what the league makes from the same shots
// (nba-pipeline shot value v9: nine distance zones x five shot families x the play's context — transition, semi-transition,
// half-court, putback). Per 75 possessions on the floor
// (team possessions from the play-by-play x his share of his team's minutes that game). Data: GET /nba/stats/shot-value,
// a static file rebuilt by hand when the model is re-run.
const COLS = [
  { key: "name", label: "Player", left: true },
  { key: "team", label: "Team", left: true },
  { key: "minutes", label: "Min" },
  { key: "shots", label: "FGA" },
  { key: "fga75", label: "FGA\n/75" },
  { key: "diet", label: "Shot\ndiet", left: true, nosort: true },
  { key: "exp_pps", label: "Exp\npts/shot", pct: "pct_exp" },
  { key: "pps", label: "Pts/\nshot", pct: "pct_pps" },
  // points over three yardsticks — what his shots should yield (difficulty), the league's average shot, a replacement
  // player's average shot — per 75 possessions, then in total over the stretch shown (season or last 28 days)
  { key: "added75", label: "Exp", group: "p75", pct: "pct_added75", big: true },
  { key: "lg75", label: "Avg", group: "p75", pct: "pct_lg75" },
  { key: "rep75", label: "Repl", group: "p75", pct: "pct_rep75" },
  { key: "added", label: "Exp", group: "tot" },
  { key: "lg_added", label: "Avg", group: "tot" },
  { key: "rep_added", label: "Repl", group: "tot" },
];
const DIET = ["rim", "short 3–8", "mid 8–16", "long two", "three"];

function Seg({ label, value, options, onChange }) {
  return (
    <>
      <label>{label}</label>
      <div className="sh-seg" role="radiogroup" aria-label={label}>
        {options.map(o => <button key={o.v} role="radio" aria-checked={o.v === value} onClick={() => onChange(o.v)}>{o.l}</button>)}
      </div>
    </>
  );
}


function Cell({ col, r, shades }) {
  if (col.key === "name") return <td className="name l">{r.name}</td>;
  if (col.key === "team") return <td className="team l"><TeamChip team={r.team} /></td>;
  if (col.key === "minutes") return <td>{r.minutes == null ? "—" : r.minutes.toLocaleString()}</td>;
  if (col.key === "fga75") return <td>{r.fga75.toFixed(1)}</td>;
  if (col.key === "shots") return <td>{r.shots.toLocaleString()}</td>;
  if (col.key === "diet") {
    const title = DIET.map((n, i) => `${n} ${Math.round(100 * r.diet[i])}%`).join(" · ");
    return <td className="l"><span className="sh-diet" title={title}>{r.diet.map((w, i) => <i key={i} className={`d${i}`} style={{ width: `${100 * w}%` }} />)}</span></td>;
  }
  const v = r[col.key];
  if (v == null) return <td>—</td>;
  const text = ["added", "lg_added", "rep_added"].includes(col.key) ? signed(v, 0) : ["added75", "lg75", "rep75"].includes(col.key) ? signed(v, 2) : v.toFixed(2);
  const sh = shades?.[col.key]?.(v);
  return (
    <td className={`${col.big ? "big " : ""}${col.key === "exp_pps" ? "exp " : ""}${sh ? "shaded" : ""}`} style={sh}>
      {col.pct ? <span className="sh-v">{text}<i>{ordinal(r[col.pct])}</i></span> : text}
    </td>
  );
}

function shortDate(d) {
  return new Date(`${d}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function ordinal(n) {
  const s = ["th", "st", "nd", "rd"], v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
}

// hex chart (2026-11-29, commissioner): dark tiles in the shot charts' colors — pink above the league's points per shot
// from that spot, blue below, gray even (his points per shot pulled toward the league's by n / (n + 6), as the old charts).
// Hex AREA = his shots there per 75 possessions, full size at one global cap (meta.hex.cap) so the rim is usually full and
// other spots can still be big; hexes under the floor (meta.hex.min) are a tiny uncolored tile down to meta.hex.faint,
// and not in the data below that. Basket at the bottom.
const SQ3 = Math.sqrt(3);
const COURT_X0 = -250, COURT_Y1 = 418, COURT_W = 500, COURT_H = 470;
const cy_ = y => COURT_Y1 - y;    // legacy y (up court) → svg y (down), basket at the bottom
function Court() {
  const x3 = 220, y3 = Math.sqrt(237.5 ** 2 - 220 ** 2);
  const P = (x, y) => `${x} ${cy_(y)}`;
  return (
    <g className="hx-court">
      <rect x={-250} y={0} width={500} height={COURT_H} />
      <rect x={-80} y={cy_(138)} width={160} height={190} />
      <path d={`M ${P(-60, 138)} A 60 60 0 0 1 ${P(60, 138)}`} />
      <path d={`M ${P(-40, 0)} A 40 40 0 0 1 ${P(40, 0)}`} />
      <line x1={-40} x2={-40} y1={cy_(0)} y2={cy_(-12.5)} /><line x1={40} x2={40} y1={cy_(0)} y2={cy_(-12.5)} />
      <line x1={-30} x2={30} y1={cy_(-12.5)} y2={cy_(-12.5)} />
      <circle cx={0} cy={cy_(0)} r={7.5} />
      <line x1={-x3} x2={-x3} y1={cy_(-52)} y2={cy_(y3)} /><line x1={x3} x2={x3} y1={cy_(-52)} y2={cy_(y3)} />
      <path d={`M ${P(-x3, y3)} A 237.5 237.5 0 0 1 ${P(x3, y3)}`} />
      <path d={`M ${P(-60, 418)} A 60 60 0 0 0 ${P(60, 418)}`} />
    </g>
  );
}
function hexColor(d) {
  const t = Math.max(-1, Math.min(1, d / 0.2)), p = Math.round(100 * Math.abs(t) ** 0.6);
  return `color-mix(in srgb, var(${t >= 0 ? "--hex-hot" : "--hex-cold"}) ${p}%, var(--hex-mid))`;
}
function HexChart({ r, hex }) {
  const [tip, setTip] = useState(null);
  if (!hex || !r.hex?.length) return <div className="sh-panel-empty">No chart yet.</div>;
  const R = hex.r, corner = [...Array(6)].map((_, k) => [Math.cos((60 * k - 30) * Math.PI / 180), Math.sin((60 * k - 30) * Math.PI / 180)]);
  const cells = r.hex.map(([q, rr, n, pts, sm]) => {
    const f = 75 * n / r.poss, lg = hex.league[`${q},${rr}`] ?? pts / n;
    // color: the smoothed, balanced value from the export (neighbors of the same type, credibility, totals kept); the
    // hover keeps his raw numbers
    const d = sm ?? (pts / n - lg) * n / (n + 6);
    // under the floor (meta.hex.faint up to meta.hex.min, 2026-11-30): a tiny tile in the even color, just to say
    // something is there
    const faint = f < hex.min;
    const s = faint ? 0.22 * R : 0.92 * R * Math.sqrt(Math.min(f, hex.cap) / hex.cap);
    const cx = R * SQ3 * (q + rr / 2), cy = cy_(R * 1.5 * rr);
    return { key: `${q},${rr}`, cx, cy, n, pts, lg, f, fill: faint ? "var(--hex-mid)" : hexColor(d), pts6: corner.map(([a, b]) => `${(cx + s * a).toFixed(1)},${(cy + s * b).toFixed(1)}`).join(" ") };
  });
  return (
    <div className="hx">
      <svg viewBox={`${COURT_X0} -6 ${COURT_W} ${COURT_H + 12}`} onMouseLeave={() => setTip(null)}>
        <Court />
        {cells.map(c => <polygon key={c.key} points={c.pts6} style={{ fill: c.fill }} className={tip?.key === c.key ? "on" : ""} onMouseEnter={() => setTip(c)} />)}
      </svg>
      <div className="hx-foot">
        {tip ? <span>{tip.n} shot{tip.n === 1 ? "" : "s"} · {(tip.pts / tip.n).toFixed(2)} pts/shot · league {tip.lg.toFixed(2)} · {tip.f.toFixed(2)} per 75</span>
          : <span className="hx-key"><i style={{ background: hexColor(-0.2) }} />below league<i style={{ background: "var(--hex-mid)" }} />even<i style={{ background: hexColor(0.2) }} />above</span>}
      </div>
    </div>
  );
}

// the shot line (2026-10-24): points per shot by distance — his actual and what the league expects from those same
// shots, each smoothed over 2 ft (twos and threes apart, never across the line), his shots per foot underneath
function ShotLine({ dist }) {
  const [hover, setHover] = useState(null);
  if (!dist) return null;
  const W = 360, H = 176, L = 30, R = 10, T = 14, VB = 26, B = H - 22, top = T, bot = B - VB - 6;
  const x = f => L + (f / 30) * (W - L - R), y = v => bot - (Math.min(v, 1.8) / 1.8) * (bot - top);
  const all = [...(dist.two || []), ...(dist.three || [])];
  const maxN = Math.max(1, ...all.map(d => d[1]));
  const line = (seg, k) => {
    const pts = seg.filter(d => d[k] != null).map(d => `${x(d[0]).toFixed(1)},${y(d[k]).toFixed(1)}`);
    return pts.length > 1 ? pts.join(" ") : null;
  };
  const near = hover == null ? null : all.reduce((b, d) => (Math.abs(d[0] - hover) < Math.abs(b[0] - hover) ? d : b), all[0]);
  return (
    <div className="sh-line">
      <div className="sh-line-key"><span className="act">actual</span><span className="exp">expected for his shots</span><span className="vol">his shots</span></div>
      <svg viewBox={`0 0 ${W} ${H}`} onMouseMove={e => { const b = e.currentTarget.getBoundingClientRect(); setHover(((e.clientX - b.left) / b.width * W - L) / (W - L - R) * 30); }} onMouseLeave={() => setHover(null)}>
        {[0.5, 1.0, 1.5].map(v => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="g" /><text x={L - 5} y={y(v) + 4} className="ax" textAnchor="end">{v.toFixed(1)}</text></g>)}
        {[0, 5, 10, 15, 20, 25, 30].map(f => <text key={f} x={x(f)} y={H - 6} className="ax" textAnchor="middle">{f === 30 ? "30 ft" : f}</text>)}
        <line x1={x(23.75)} x2={x(23.75)} y1={top} y2={B} className="three" />
        {all.map((d, i) => d[1] > 0 && <rect key={i} x={x(d[0]) - 3} width="6" y={B - (d[1] / maxN) * VB} height={(d[1] / maxN) * VB} className="vol" />)}
        {["two", "three"].map(s => dist[s] && <g key={s}>
          {line(dist[s], 3) && <polyline points={line(dist[s], 3)} className="exp" />}
          {line(dist[s], 2) && <polyline points={line(dist[s], 2)} className="act" />}
        </g>)}
        {near && <g><line x1={x(near[0])} x2={x(near[0])} y1={top} y2={B} className="cur" />
          <text x={Math.min(x(near[0]) + 6, W - 150)} y={top + 10} className="tip">{near[0]} ft · {near[1]} shot{near[1] === 1 ? "" : "s"}{near[2] != null ? ` · ${near[2].toFixed(2)} vs ${near[3].toFixed(2)}` : ""}</text></g>}
      </svg>
    </div>
  );
}

// make % by distance (2026-10-25, commissioner: "the shooting curve representing what they should be shooting, shaded
// above or below the league average, and their actual shooting % for those shots as points"): the league's make % from
// each distance (thin line); what an average shooter would make on HIS shots there — the shot-difficulty model, every
// factor but who's shooting (curve, the gap to the league shaded: above = easier looks than usual, below = harder); his
// actual make % per 2-ft bin as points, sized by attempts — green when above what HE should make on those shots, red below
// (the curve is tailored to the player: shot difficulty × his credibility-weighted make rate). Twos and threes apart.
function FgLine({ fg }) {
  const [hover, setHover] = useState(null);
  if (!fg) return null;
  const W = 360, H = 200, L = 36, R = 10, T = 10, B = H - 22;
  const x = f => L + (f / 30) * (W - L - R), y = v => B - Math.max(0, Math.min(1, v)) * (B - T);
  const segs = ["two", "three"].filter(k => fg[k]);
  const pts = segs.flatMap(k => fg[k].pts.map(p => ({ k, f: p[0], n: p[1], v: p[2], e: p[3] })));
  const maxN = Math.max(1, ...pts.map(p => p.n));
  const r = n => 2.5 + 5.5 * Math.sqrt(n / maxN);
  const band = k => {
    const c = fg[k].curve.filter(d => d[2] != null);
    if (c.length < 2) return null;
    return [...c.map(d => `${x(d[0])},${y(d[2])}`), ...[...c].reverse().map(d => `${x(d[0])},${y(d[1])}`)].join(" ");
  };
  const curve = (k, i) => fg[k].curve.filter(d => d[i] != null).map(d => `${x(d[0])},${y(d[i])}`).join(" ");
  const near = hover == null || !pts.length ? null : pts.reduce((b, p) => (Math.abs(p.f - hover) < Math.abs(b.f - hover) ? p : b), pts[0]);
  const at = p => { const c = fg[p.k].curve.find(d => d[0] === Math.round(p.f)); return c || [p.f, null, null]; };
  return (
    <div className="sh-line">
      <div className="sh-line-key"><span className="lg">league</span><span className="exp" title="his credibility-weighted make rate × the difficulty of his shots">he should make</span><span className="pt up">made more</span><span className="pt dn">made less</span></div>
      <svg viewBox={`0 0 ${W} ${H}`} onMouseMove={e => { const b = e.currentTarget.getBoundingClientRect(); setHover(((e.clientX - b.left) / b.width * W - L) / (W - L - R) * 30); }} onMouseLeave={() => setHover(null)}>
        {[0, 0.25, 0.5, 0.75, 1].map(v => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="g" /><text x={L - 5} y={y(v) + 4} className="ax" textAnchor="end">{Math.round(v * 100)}%</text></g>)}
        {[0, 5, 10, 15, 20, 25, 30].map(f => <text key={f} x={x(f)} y={H - 6} className="ax" textAnchor="middle">{f === 30 ? "30 ft" : f}</text>)}
        <line x1={x(23.75)} x2={x(23.75)} y1={T} y2={B} className="three" />
        {segs.map(k => <g key={k}>
          {band(k) && <polygon points={band(k)} className="band" />}
          <polyline points={curve(k, 1)} className="lgl" />
          {curve(k, 2) && <polyline points={curve(k, 2)} className="exp" />}
        </g>)}
        {pts.map((p, i) => <circle key={i} cx={x(p.f)} cy={y(p.v)} r={r(p.n)} className={`pt ${p.e == null ? "" : p.v >= p.e ? "up" : "dn"}`} />)}
        {near && <g><line x1={x(near.f)} x2={x(near.f)} y1={T} y2={B} className="cur" />
          <text x={Math.min(x(near.f) + 6, W - 196)} y={T + 10} className="tip">{`${near.f - 1}–${near.f + 1} ft · ${near.n} shot${near.n === 1 ? "" : "s"} · made ${Math.round(near.v * 100)}%`
            + (near.e != null ? ` · he should ${Math.round(near.e * 100)}%` : "") + (at(near)[1] != null ? ` · league ${Math.round(at(near)[1] * 100)}%` : "")}</text></g>}
      </svg>
    </div>
  );
}

function ChartPanel({ r, hex }) {
  if (!r) return <aside className="sh-panel"><div className="sh-panel-empty">Click a player.</div></aside>;
  return (
    <aside className="sh-panel">
      <div className="sh-panel-head">
        <div className="sh-panel-name"><b>{r.name}</b><span className="sh-panel-team">{r.team}</span></div>
        <div className="sh-panel-nums">
          <div><b className={r.added75 < 0 ? "neg" : ""}>{signed(r.added75, 2)}</b><span>over exp /75</span></div>
          <div><b className={r.lg75 < 0 ? "neg" : ""}>{r.lg75 == null ? "—" : signed(r.lg75, 2)}</b><span>over avg /75</span></div>
          <div><b className={r.rep75 < 0 ? "neg" : ""}>{r.rep75 == null ? "—" : signed(r.rep75, 2)}</b><span>over repl /75</span></div>
          <div><b>{r.pps.toFixed(2)}</b><span>pts/shot <i>{ordinal(r.pct_pps)}</i></span></div>
          <div><b>{r.exp_pps.toFixed(2)}</b><span>expected <i>{ordinal(r.pct_exp)}</i></span></div>
          <div><b>{r.fga75.toFixed(1)}</b><span>FGA /75</span></div>
        </div>
      </div>
      <div className="sh-chart"><HexChart key={r.pid} r={r} hex={hex} /></div>
      {r.fg ? <FgLine fg={r.fg} /> : <ShotLine dist={r.dist} />}
    </aside>
  );
}

export default function Shooting() {
  const [data, setData] = useState(null);
  const [sort, setSort] = useState({ key: "shots", dir: -1 });   // most attempts first (2026-10-24)
  const [end, setEnd] = useState("best");
  const [sel, setSel] = useState(null);
  const [query, setQuery] = useState("");
  const [team, setTeam] = useState("");
  const [page, setPage] = useState(0);
  const [minShots, setMinShots] = useState(0);
  const [span, setSpan] = useState("season");     // season | recent = the last 28 days (2026-11-29)
  const PAGE = 25;

  const league = useLeague();
  useEffect(() => {
    fetch(`${API}/nba/stats/shot-value${leagueQ(league)}`, { credentials: "include", cache: "no-cache" }).then(r => r.json()).then(setData).catch(() => setData({ players: [] }));
  }, [league]);

  const recent = data?.recent;
  const all = useMemo(() => (span === "recent" && recent ? recent.players : data?.players) || [], [data, recent, span]);
  const rows = useMemo(() => {
    const list = all.filter(p => matches(p.name, query) && (!team || (p.team || "").split("/").includes(team)) && p.shots >= minShots);
    const k = sort.key, d = sort.dir * (end === "best" ? 1 : -1);
    list.sort((a, b) => (typeof a[k] === "string" ? a[k].localeCompare(b[k]) : (a[k] ?? -1e9) - (b[k] ?? -1e9)) * d);
    return list;
  }, [all, sort, end, query, team, minShots]);
  const shades = useMemo(() => Object.fromEntries(["added75", "lg75", "rep75", "added", "lg_added", "rep_added"].map(k => [k, makeShade(all.map(p => p[k]))])), [all]);
  const teams = useMemo(() => [...new Set(all.flatMap(p => (p.team || "").split("/")))].filter(Boolean).sort(), [all]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const pg = Math.min(page, pages - 1);
  const slice = rows.slice(pg * PAGE, pg * PAGE + PAGE);

  const current = useMemo(() => rows.find(r => r.pid === sel) || slice[0] || null, [rows, slice, sel]);

  function clickHeader(col) {
    if (col.nosort) return;
    setPage(0);
    setSort(s => s.key === col.key ? { key: col.key, dir: -s.dir } : { key: col.key, dir: typeof (data?.players?.[0]?.[col.key]) === "string" ? 1 : -1 });
  }

  return (
    <div className="site-ui stats-ui" style={{ minHeight: "100vh" }}>
      <MainNav />
      <div style={{ padding: "24px clamp(16px, 4vw, 24px)", maxWidth: 1480, boxSizing: "border-box", minWidth: 0 }}>
        <StatsNav />
        <div className="sh-head">
          <h1 className="sh-title">Shooting</h1>
          <span className="sh-meta">{span === "recent" && recent ? `Last ${recent.days} days · ${shortDate(recent.from)} – ${shortDate(recent.to)} · ${recent.games} games` : seasonLabel(data?.meta, league)} · top 300 shot-takers · per 75 possessions</span>
        </div>
        <ShootingTabs />
        <div className="sh-bar">
          {recent && <Seg label="Games" value={span} options={[{ v: "season", l: "Season" }, { v: "recent", l: `Last ${recent.days} days` }]} onChange={v => { setSpan(v); setPage(0); }} />}
          <Seg label="Show" value={end} options={[{ v: "best", l: "Best first" }, { v: "worst", l: "Worst first" }]} onChange={v => { setEnd(v); setPage(0); }} />
          <TableFilter query={query} setQuery={q => { setQuery(q); setPage(0); }} team={team} setTeam={t => { setTeam(t); setPage(0); }} teams={teams} />
          <select className="sh-min" value={minShots} onChange={e => { setMinShots(+e.target.value); setPage(0); }} aria-label="Minimum shots">
            {[[0, "Any number of shots"], [10, "10+ shots"], [25, "25+ shots"], [50, "50+ shots"], [100, "100+ shots"], [250, "250+ shots"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <span className="sh-key"><i className="d0" style={{ background: "var(--accent)" }} />rim<i className="d1" style={{ background: "color-mix(in srgb, var(--text) 75%, transparent)" }} />3–8 ft<i className="d2" style={{ background: "color-mix(in srgb, var(--text) 50%, transparent)" }} />8–16<i className="d3" style={{ background: "color-mix(in srgb, var(--text) 28%, transparent)" }} />long two<i className="d4" style={{ background: "var(--diet-three)" }} />three</span>
        </div>
        {data === null ? <p style={{ fontSize: 14 }}>Loading…</p> : (
          <div className="sh-layout">
          <section className="sh-card">
            {rows.length === 0 ? <div className="sh-empty">No data.</div> : (
              <table className="sh-table">
                <thead>
                  <tr>
                    <th className="l" rowSpan={2}>#</th>
                    {COLS.map((c, i) => c.group ? (COLS[i - 1]?.group !== c.group &&
                      <th key={c.group} colSpan={COLS.filter(x => x.group === c.group).length} className="grp">
                        {c.group === "p75" ? "Over · per 75" : `Over · ${span === "recent" && recent ? `${recent.days} days` : "season"}`}</th>)
                      : <th key={c.key} rowSpan={2} className={`${c.left ? "l" : ""}${sort.key === c.key ? " on" : ""}`} onClick={() => clickHeader(c)}
                        aria-sort={sort.key === c.key ? (sort.dir * (end === "best" ? 1 : -1) > 0 ? "ascending" : "descending") : undefined}>{c.label}</th>)}
                  </tr>
                  <tr>
                    {COLS.filter(c => c.group).map((c, i, g) => <th key={c.key} className={`${sort.key === c.key ? "on" : ""}${g[i - 1] && g[i - 1].group !== c.group ? " gs" : ""}`} onClick={() => clickHeader(c)}
                      aria-sort={sort.key === c.key ? (sort.dir * (end === "best" ? 1 : -1) > 0 ? "ascending" : "descending") : undefined}>{c.label}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {slice.map((r, i) => (
                    <tr key={r.pid} className={`${pg === 0 && i < 3 && !query && !team ? (end === "best" ? "top" : "bottom") : ""}${current?.pid === r.pid ? " sel" : ""}`} style={teamEdge(r.team)} onClick={() => setSel(r.pid)}>
                      <td className="rk l">{pg * PAGE + i + 1}</td>
                      {COLS.map(c => <Cell key={c.key} col={c} r={r} shades={shades} />)}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <Pager page={pg} pages={pages} total={rows.length} size={PAGE} setPage={setPage} />
          </section>
          <ChartPanel r={current} hex={data?.meta?.hex} />
          </div>
        )}
      </div>
    </div>
  );
}
