import { useEffect, useMemo, useRef, useState } from "react";
import MainNav from "../../components/shared/MainNav";
import StatsNav from "./StatsNav";
import { TeamChip } from "./StatsControls";
import { useLeague } from "./statsLeague";
import "./Rebounding.css";
import "./Rotations.css";

// /stats/nba/lineups and /stats/wnba/lineups (2026-10-20): the lineup visualizer — a team's rotation pattern. Rows = every
// player who played for the team in the chosen games; columns = the game clock in four quarter panels (30-second
// slices); color = how often he was on the floor at that moment across those games. Games narrowed by a date range and
// conditions on players: played / played his normal minutes / missed. Static files from nba-pipeline/models/rotations.py
// (public/rotations/<season>/). Stats never link into fantasy.
// 2026-12-17 (commissioner): trade buttons (before / after each in-season trade with a top-10-minutes player; the
// builder lists them), a no-garbage-time switch (per moment: only the games not yet in garbage time at that moment), and
// Trends (the last 10 of the chosen games vs the 10 before: games, minutes, starts, last 5 minutes, five-man units; a
// change beyond game-to-game noise is marked — permutation test, p ≤ 0.05).
// NBA: the season in progress from the nightly upload (/nba/stats/rotations/…); last season's static files until it has one
const SEASONS = { nba: "2026-27", wnba: "2026" };
const FALLBACK = { nba: "/rotations/2025-26" };
const base = league => (league === "wnba" ? `/rotations/wnba-${SEASONS.wnba}` : `/nba/stats/rotations/${SEASONS.nba}`);
const MODES = [["played", "played"], ["normal", "played normal minutes"], ["missed", "missed"]];

import { ramp, RAMP_CSS } from "./statsRamp";

// a player's normal minutes: inside the box-plot fences (1.5 × IQR beyond the quartiles) of all his games for this team
function fences(mins) {
  const v = mins.filter(x => x != null).sort((a, b) => a - b);
  if (v.length < 4) return [-Infinity, Infinity];
  const q = p => { const k = (v.length - 1) * p, lo = Math.floor(k), hi = Math.ceil(k); return v[lo] + (v[hi] - v[lo]) * (k - lo); };
  const q1 = q(0.25), q3 = q(0.75), iqr = q3 - q1;
  return [q1 - 1.5 * iqr, q3 + 1.5 * iqr];
}

// a change is marked when a random split of the same 2 × 10 games into two groups gives a gap that big under 5% of the
// time (two-sided permutation test, 2,000 seeded shuffles: the marks don't flicker); fewer than 3 games a side = no call
const SIG = 0.05;
const mean = x => x.reduce((a, b) => a + b, 0) / x.length;
function rng(seed) {
  let s = seed >>> 0;
  return () => { s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
function permP(a, b, N = 2000) {
  if (a.length < 3 || b.length < 3) return 1;
  const x = a.concat(b), n = x.length, na = a.length, tot = x.reduce((u, v) => u + v, 0);
  const obs = Math.abs(mean(b) - mean(a));
  if (obs < 1e-9) return 1;
  const r = rng(n * 7919 + Math.round(tot * 1000)); let hit = 0;
  for (let it = 0; it < N; it++) {
    let sa = 0;
    for (let i = 0; i < na; i++) { const j = i + Math.floor(r() * (n - i)); const t = x[i]; x[i] = x[j]; x[j] = t; sa += x[i]; }
    if (Math.abs((tot - sa) / (n - na) - sa / na) >= obs - 1e-9) hit++;
  }
  return (hit + 1) / (N + 1);
}
// signed mark: +1 up, −1 down, 0 not beyond noise
const mark = (a, b) => (permP(a, b) <= SIG ? Math.sign(mean(b) - mean(a)) : 0);
// share of 30-second slice j before garbage time began (1 = all of it; no garbage time = 1)
const fracOf = (g, j, bin, on) => (!on || g.gt == null ? 1 : Math.max(0, Math.min(1, (g.gt - j * bin) / bin)));
const lastName = n => n.split(" ").slice(1).join(" ") || n;
const niceDay = d => new Date(`${d}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });
const dayBefore = d => { const x = new Date(`${d}T12:00:00Z`); x.setUTCDate(x.getUTCDate() - 1); return x.toISOString().slice(0, 10); };

function trendsOf(T, games, S, bin, noGarb) {
  const k = Math.min(10, Math.floor(games.length / 2));
  if (k < 3) return null;
  const last = games.slice(-k), prev = games.slice(-2 * k, -k), c0 = S - (5 * 60) / bin;
  const per = (W, i) => {
    const mins = [], close = [], played = [], st = []; let starts = 0, cOn = 0, cAv = 0;
    for (const g of W) {
      played.push(g.m[i] == null ? 0 : 1);
      if (g.m[i] == null) continue;
      mins.push(Math.max(0, g.m[i] - (noGarb ? (g.gs?.[i] || 0) / 60 : 0)));
      st.push(g.st?.includes(i) ? 1 : 0);
      if (g.st?.includes(i)) starts++;
      let on = 0, av = 0;
      for (let j = c0; j < S; j++) { const f = fracOf(g, j, bin, noGarb); av += f * bin; on += (g.s[i]?.[j] || 0) * f; }
      if (av > 0) { close.push(on / av); cOn += on; cAv += av; }
    }
    return { gp: mins.length, played, st, mins, starts, close, mpg: mins.length ? mean(mins) : null, cl: cAv ? cOn / cAv : null, tot: mins.reduce((a, b) => a + b, 0) };
  };
  const rows = [];
  T.players.forEach((p, i) => {
    const P = per(prev, i), L = per(last, i);
    if (!P.gp && !L.gp) return;
    rows.push({ name: p.name, P, L, tg: mark(P.played, L.played), tm: mark(P.mins, L.mins), ts: mark(P.st, L.st), tc: mark(P.close, L.close) });
  });
  rows.sort((a, b) => b.L.tot - a.L.tot || b.P.tot - a.P.tot);
  const lastCount = {};
  T.players.forEach(p => { const l = lastName(p.name); lastCount[l] = (lastCount[l] || 0) + 1; });
  const short = i => { const n = T.players[i].name, l = lastName(n); return lastCount[l] > 1 ? `${n[0]}. ${l}` : l; };
  const uSec = u => (noGarb ? u[5] : u[5] + u[6]) / 60;
  const units = new Map();
  [prev, last].forEach((W, w) => W.forEach((g, gi) => (g.u || []).forEach(u => {
    const key = u.slice(0, 5).join("-");
    if (!units.has(key)) units.set(key, { ids: u.slice(0, 5), a: [new Array(k).fill(0), new Array(k).fill(0)] });
    units.get(key).a[w][gi] += uSec(u);
  })));
  const U = [...units.values()].map(x => ({ name: x.ids.map(short).join(" · "), P: mean(x.a[0]), L: mean(x.a[1]), t: mark(x.a[0], x.a[1]) }))
    .filter(x => Math.max(x.P, x.L) >= 1).sort((a, b) => Math.max(b.P, b.L) - Math.max(a.P, a.L)).slice(0, 10);
  const sig = [];
  for (const r of rows) {
    const n = short(T.players.findIndex(p => p.name === r.name));
    if (r.tg) sig.push(`${n} games ${r.P.gp} → ${r.L.gp}`);
    if (r.tm) sig.push(`${n} minutes ${r.P.mpg.toFixed(1)} → ${r.L.mpg.toFixed(1)}`);
    if (r.ts) sig.push(`${n} starts ${r.P.starts} of ${r.P.gp} → ${r.L.starts} of ${r.L.gp}`);
    if (r.tc) sig.push(`${n} last 5 min ${Math.round(100 * r.P.cl)}% → ${Math.round(100 * r.L.cl)}%`);
  }
  for (const u of U) if (u.t) sig.push(`${u.name} ${u.P.toFixed(1)} → ${u.L.toFixed(1)} min`);
  return { k, prev, last, rows, units: U, sig };
}

function Change({ a, b, t, fmt }) {
  if (a == null && b == null) return <td />;
  return <td className={t ? "rt-sigc" : undefined}>{a == null ? "–" : fmt(a)} → {b == null ? "–" : fmt(b)}{t ? (t > 0 ? " ▲" : " ▼") : ""}</td>;
}

function Trends({ tr }) {
  if (!tr) return <p className="rb-empty">Needs at least 6 games.</p>;
  const span = W => `${niceDay(W[0].d)} – ${niceDay(W[W.length - 1].d)}`;
  return (
    <div className="rt-trend">
      <p>Last {tr.k} games ({span(tr.last)}) vs the {tr.k} before ({span(tr.prev)})</p>
      <p className="rt-sig">{tr.sig.length ? <><b>Significant:</b> {tr.sig.join("; ")}</> : "Nothing significant."}</p>
      <div className="rt-tw"><table className="rt-t">
        <thead><tr><th>Player</th><th>Games</th><th>Minutes</th><th>Starts</th><th>Last 5 min</th></tr></thead>
        <tbody>{tr.rows.map(r => (
          <tr key={r.name}>
            <td>{r.name}</td>
            <Change a={r.P.gp} b={r.L.gp} t={r.tg} fmt={v => String(v)} />
            <Change a={r.P.mpg} b={r.L.mpg} t={r.tm} fmt={v => v.toFixed(1)} />
            <Change a={r.P.gp ? r.P.starts : null} b={r.L.gp ? r.L.starts : null} t={r.ts} fmt={v => String(v)} />
            <Change a={r.P.cl} b={r.L.cl} t={r.tc} fmt={v => `${Math.round(100 * v)}%`} />
          </tr>))}</tbody>
      </table></div>
      {tr.units.length > 0 && <div className="rt-tw"><table className="rt-t">
        <thead><tr><th>Five-man unit</th><th>Minutes per game</th></tr></thead>
        <tbody>{tr.units.map(u => (
          <tr key={u.name}><td>{u.name}</td><Change a={u.P} b={u.L} t={u.t} fmt={v => v.toFixed(1)} /></tr>))}</tbody>
      </table></div>}
    </div>
  );
}

function Heat({ rows, slices, quarter, bin, nGames, den, noGarb }) {
  const ref = useRef(null), wrap = useRef(null);
  const [w, setW] = useState(900);
  const [tip, setTip] = useState(null);
  useEffect(() => {
    const ro = new ResizeObserver(e => setW(Math.max(560, Math.floor(e[0].contentRect.width))));
    if (wrap.current) ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);
  const LAB = 230, GAP = 10, RH = 22, TOP = 26, perQ = slices / 4;
  const pw = (w - LAB - 3 * GAP) / 4, cw = pw / perQ, H = TOP + rows.length * RH + 6;
  useEffect(() => {
    const xOf = j => LAB + Math.floor(j / perQ) * (pw + GAP) + (j % perQ) * cw;
    const c = ref.current; if (!c) return;
    const dpr = window.devicePixelRatio || 1; c.width = w * dpr; c.height = H * dpr; c.style.width = `${w}px`; c.style.height = `${H}px`;
    const g = c.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, H);
    const css = getComputedStyle(c), text = css.getPropertyValue("--text").trim() || "#eee", bg = css.getPropertyValue("--surface-2").trim() || "#222";
    g.font = "700 13px " + (css.getPropertyValue("--font-body") || "sans-serif"); g.fillStyle = text; g.textBaseline = "middle"; g.textAlign = "center";
    ["1st", "2nd", "3rd", "4th"].forEach((l, q) => g.fillText(l, LAB + q * (pw + GAP) + pw / 2, 12));
    rows.forEach((r, y) => {
      const yy = TOP + y * RH;
      g.textAlign = "left"; g.font = "700 13px " + css.getPropertyValue("--font-body"); g.fillStyle = text; g.fillText(r.name, 0, yy + RH / 2);
      g.textAlign = "right"; g.font = "500 12px " + css.getPropertyValue("--font-body"); g.fillText(`${r.gp} g · ${r.mpg.toFixed(1)} min`, LAB - 10, yy + RH / 2);
      for (let q = 0; q < 4; q++) { g.fillStyle = bg; g.fillRect(LAB + q * (pw + GAP), yy + 1, pw, RH - 2); }
      // solid colors on a multi-hue ramp (25 / 50 / 75% read as different colors), no transparency
      r.share.forEach((v, j) => {
        if (v < 0.01) return;
        g.fillStyle = ramp(v);
        g.fillRect(Math.floor(xOf(j)), yy + 1, Math.ceil(cw) + 1, RH - 2);
      });
    });
  }, [rows, w, H, pw, cw, perQ]);
  const onMove = e => {
    const r = ref.current.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const row = Math.floor((y - TOP) / RH), q = Math.floor((x - LAB) / (pw + GAP)), inq = x - LAB - q * (pw + GAP);
    if (row < 0 || row >= rows.length || q < 0 || q > 3 || inq < 0 || inq > pw) { setTip(null); return; }
    const j = q * perQ + Math.floor(inq / cw), sec = (j % perQ) * bin, clock = quarter * 60 - sec;
    const mm = Math.floor(clock / 60), ss = String(clock % 60).padStart(2, "0");
    const n = noGarb ? Math.round(den[j]) : nGames;
    setTip({ x: e.clientX, y: e.clientY, t: noGarb && n === 0 ? `Q${q + 1} ${mm}:${ss}: every game was garbage time by now`
      : `${rows[row].name} · Q${q + 1} ${mm}:${ss}: on the floor in ${Math.round(100 * rows[row].share[j])}% of the ${n} games${noGarb ? " not yet in garbage time" : ""}` });
  };
  return (
    <div ref={wrap} className="rt-wrap">
      <canvas ref={ref} onMouseMove={onMove} onMouseLeave={() => setTip(null)} />
      {tip && <div className="rt-tip" style={{ left: Math.min(tip.x + 14, window.innerWidth - 320), top: tip.y + 14 }}>{tip.t}</div>}
    </div>
  );
}

export default function Rotations() {
  const league = useLeague();
  const [B, setB] = useState(base(league));
  useEffect(() => { setB(base(league)); }, [league]);
  const [idx, setIdx] = useState(null);
  const [team, setTeam] = useState("");
  const [T, setT] = useState(null);
  const [conds, setConds] = useState([]);
  const [range, setRange] = useState(["", ""]);
  const [noGarb, setNoGarb] = useState(false);
  const [tab, setTab] = useState("rotation");
  useEffect(() => {
    fetch(`${B}/index.json`).then(r => { if (!r.ok) throw r; return r.json(); })
      .then(d => { setIdx(d); setTeam(t => (d.teams.includes(t) ? t : d.teams[0])); })
      .catch(() => { if (FALLBACK[league] && B !== FALLBACK[league]) setB(FALLBACK[league]); else setIdx({ teams: [] }); });
  }, [B, league]);
  useEffect(() => {
    if (!team) return;
    let live = true;
    fetch(`${B}/${team}.json`).then(r => r.json()).then(d => {
      if (!live) return;
      setT(d); setConds([]); setRange([d.games[0]?.d || "", d.games[d.games.length - 1]?.d || ""]);
    });
    return () => { live = false; };
  }, [B, team]);

  const view = useMemo(() => {
    if (!T || !idx) return null;
    const G = T.games, n = T.players.length, S = idx.slices, bin = idx.bin;
    const info = T.players.map((p, i) => {
      const played = G.map((g, k) => (g.m[i] != null ? k : -1)).filter(k => k >= 0);
      return { first: played[0] ?? -1, last: played[played.length - 1] ?? -1, fence: fences(G.map(g => g.m[i])) };
    });
    const ok = (g, k, c) => {
      const m = g.m[c.p];
      if (c.mode === "played") return m != null;
      if (c.mode === "normal") return m != null && m >= info[c.p].fence[0] && m <= info[c.p].fence[1];
      return m == null && k >= info[c.p].first && k <= info[c.p].last;   // missed: a game inside his stretch with the team
    };
    const games = G.filter((g, k) => (!range[0] || g.d >= range[0]) && (!range[1] || g.d <= range[1]) && conds.every(c => ok(g, k, c)));
    // no garbage time: each moment averages only the games not yet in garbage time then (den = how many)
    const den = new Array(S).fill(0);
    for (const g of games) for (let j = 0; j < S; j++) den[j] += fracOf(g, j, bin, noGarb);
    const rows = [];
    for (let i = 0; i < n; i++) {
      const on = new Array(S).fill(0); let gp = 0, mins = 0;
      for (const g of games) {
        if (g.m[i] == null) continue;
        gp++; mins += Math.max(0, g.m[i] - (noGarb ? (g.gs?.[i] || 0) / 60 : 0));
        const s = g.s[i]; if (s) for (let j = 0; j < S; j++) on[j] += (s[j] * fracOf(g, j, bin, noGarb)) / bin;
      }
      if (gp === 0) continue;
      rows.push({ name: T.players[i].name, gp, mpg: mins / gp, avg: mins / games.length, share: on.map((v, j) => (den[j] > 0 ? v / den[j] : 0)) });
    }
    rows.sort((a, b) => b.avg - a.avg);
    const w = games.filter(g => g.pts > g.opts).length;
    return { games, rows, w, l: games.length - w, den, tr: trendsOf(T, games, S, bin, noGarb) };
  }, [T, idx, conds, range, noGarb]);

  // trade buttons: the whole season, then before / after each in-season trade the builder kept (a top-10-minutes player)
  const presets = useMemo(() => {
    if (!T?.trades?.length) return [];
    const first = T.games[0]?.d || "", lastD = T.games[T.games.length - 1]?.d || "";
    const out = [{ key: "all", label: "Whole season", r: [first, lastD] }];
    for (const tr of T.trades) {
      const who = tr.key.map(lastName).join(", "), title = `${niceDay(tr.d)}: in ${tr.in.join(", ") || "–"} · out ${tr.out.join(", ") || "–"}`;
      out.push({ key: `${tr.d}b`, label: `Before ${who} trade`, r: [first, dayBefore(tr.d)], title });
      out.push({ key: `${tr.d}a`, label: `After ${who} trade`, r: [tr.d, lastD], title, off: !T.games.some(g => g.d >= tr.d) });
    }
    return out;
  }, [T]);

  return (
    <div className="site-ui stats-ui" style={{ minHeight: "100vh" }}>
      <MainNav />
      <div style={{ padding: "24px clamp(16px, 4vw, 24px)", maxWidth: 1320, boxSizing: "border-box", minWidth: 0 }}>
        <StatsNav />
        <div className="rb-head">
          <h1 className="rb-title">Lineups</h1>
          <span className="rb-meta">{league === "wnba" ? "WNBA " : ""}{idx?.season || SEASONS[league]} · rotation patterns · how often each player was on the floor, moment by moment</span>
        </div>
        <div className="rt-bar">
          <select value={team} onChange={e => setTeam(e.target.value)} aria-label="Team">{(idx?.teams || []).map(t => <option key={t} value={t}>{t}</option>)}</select>
          {T && <>
            <label className="rt-dates">from <input type="date" value={range[0]} min={T.games[0]?.d} max={range[1]} onChange={e => setRange([e.target.value, range[1]])} /></label>
            <label className="rt-dates">to <input type="date" value={range[1]} min={range[0]} max={T.games[T.games.length - 1]?.d} onChange={e => setRange([range[0], e.target.value])} /></label>
          </>}
          <div className="rb-seg" role="radiogroup" aria-label="Garbage time">
            {[[false, "All minutes"], [true, "No garbage time"]].map(([v, l]) => <button key={l} type="button" role="radio" aria-checked={noGarb === v} onClick={() => setNoGarb(v)}>{l}</button>)}
          </div>
        </div>
        {presets.length > 0 && <div className="rt-bar">
          <div className="rb-seg rt-trades" role="radiogroup" aria-label="Trades">
            {presets.map(p => <button key={p.key} type="button" role="radio" title={p.title} disabled={p.off}
              aria-checked={presets.find(q => range[0] === q.r[0] && range[1] === q.r[1])?.key === p.key} onClick={() => setRange(p.r)}>{p.label}</button>)}
          </div>
        </div>}
        {T && <div className="rt-bar">
          {conds.map((c, k) => (
            <span key={k} className="rt-cond">
              <select value={c.p} onChange={e => setConds(cs => cs.map((x, j) => (j === k ? { ...x, p: +e.target.value } : x)))} aria-label="Player">
                {T.players.map((p, i) => <option key={p.pid} value={i}>{p.name}</option>)}
              </select>
              <select value={c.mode} onChange={e => setConds(cs => cs.map((x, j) => (j === k ? { ...x, mode: e.target.value } : x)))} aria-label="Condition">
                {MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
              <button type="button" onClick={() => setConds(cs => cs.filter((_, j) => j !== k))} aria-label="Remove condition">×</button>
            </span>))}
          <button type="button" className="rt-add" onClick={() => setConds(cs => [...cs, { p: 0, mode: "played" }])}>+ Only games when…</button>
        </div>}
        {view && <div className="rt-head">
          <div className="rb-seg" role="radiogroup" aria-label="View">
            {[["rotation", "Rotation"], ["trends", "Trends"]].map(([v, l]) => <button key={v} type="button" role="radio" aria-checked={tab === v} onClick={() => setTab(v)}>{l}</button>)}
          </div>
          <TeamChip team={team} bare />
          <b>{view.w}-{view.l}</b>
          <span>{view.games.length} of {T.games.length} games</span>
          {tab === "rotation" && <span className="rt-legend">on the floor in <i style={{ background: RAMP_CSS }} /> 0% · 25% · 50% · 75% · 100% of these games</span>}
        </div>}
        {idx && !idx.teams.length && <p className="rb-empty">Not built yet.</p>}
        {!view && !(idx && !idx.teams.length) && <p style={{ fontSize: 14 }}>Loading…</p>}
        {view && (view.games.length === 0 ? <p className="rb-empty">No games match.</p>
          : tab === "trends" ? <Trends tr={view.tr} />
          : <Heat rows={view.rows} slices={idx.slices} quarter={idx.quarter} bin={idx.bin} nGames={view.games.length} den={view.den} noGarb={noGarb} />)}
      </div>
    </div>
  );
}
