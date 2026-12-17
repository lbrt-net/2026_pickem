import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import FantasyShell from "../../components/fantasy/FantasyShell";
import TeamIcon from "../../components/fantasy/TeamIcon";
import { Headshot, NbaTeamSquare } from "../../components/fantasy/RosterBits";
import { EntityLink } from "../../components/fantasy/links";
import { API_BASE, SEASON } from "../../components/fantasy/data";
import { ctDateTime } from "../../components/fantasy/format";
import { textOnColor } from "../../components/fantasy/teamColors";
import { NBA_TEAMS, nameLines } from "../../components/fantasy/nbaTeams";
import { useCached } from "../../components/fantasy/cache";
import useCurrentUser from "../../hooks/useCurrentUser";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { API } from "../../utils/helpers";
import "./Trades.css";

// Trades (2026-10-17; backend trades.py): the only way players move between two teams. Propose → the other team
// accepts (with any drops it needs), declines or counters → the commissioner approves. Both rosters must end up legal
// at every step (the server checks). A 2-for-1 can be sent; the other team picks its own drops and can't accept until
// its roster works (2026-12-17). Players on IR can't be traded (2026-12-17): their rows can't be picked. Everyone sees
// every trade.
// Layout: the deal builder is two rosters face to face (yours | theirs); tapping a player puts him in the deal strip
// under them. Every trade, open or over, is the same graphic (2026-12-14): one team's side | the status | the other's.
// Two tabs (2026-12-17): Make a trade (offers, the builder, trades waiting on the commissioner) | League trades
// (Passed = approved only, or All offers). The builder is three steps (2026-12-17): 1 who you trade with, 2 the players
// from both teams with the roster check under them (players ≤ the spot count, at least one G / F / C / TM each — the
// server's check), 3 send. An offer for you opens the same steps with the proposer locked in: Accept original proposal
// (only while unchanged), Send back trade proposal (only once changed) or Decline trade.

const SLOT = { BENCH: "Bench", TEAM: "TM", FLEX: "FLX", IR: "IR" };

function useJson(path, scenario, version) {
  const [data, setData] = useState(undefined);
  useEffect(() => {
    let live = true;
    fetch(`${API}${API_BASE}/${path}?scenario=${scenario}`, { credentials: "include" })
      .then(r => (r.ok ? r.json() : null)).catch(() => null)
      .then(d => { if (live) setData(d); });
    return () => { live = false; };
  }, [path, scenario, version]);
  return data;
}

function Face({ e, size = 34, w }) {
  return e.kind === "nba_team" ? <NbaTeamSquare tricode={e.id} size={size - 4} /> : <Headshot playerId={e.id} tricode={e.nba_team} width={w || size + 10} height={size} />;
}

const num = v => (v == null ? "—" : Number(v).toFixed(1));
const meta = e => (e.kind === "nba_team" ? "NBA team" : [e.position, e.nba_team].filter(Boolean).join(" · "));

// A team's header block in its own color (the Roster header's look). With onPick it's a switcher (▾ + the list).
function Plate({ team, teams, onPick }) {
  const [open, setOpen] = useState(false);
  const style = { "--team": team?.color || "var(--surface-2)", "--on": textOnColor(team?.color) };
  const inner = <><TeamIcon team={team} size={34} /><span className="tr-plate-n">{team?.name}{onPick && <span aria-hidden="true"> ▾</span>}</span></>;
  if (!onPick) return <div className="tr-plate" style={style}>{inner}</div>;
  return (
    <div className="tr-plate-wrap" onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}>
      <button type="button" className="tr-plate" style={style} aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(o => !o)}>{inner}</button>
      {open && <TeamList teams={teams} on={team} onPick={t => { setOpen(false); onPick(t); }} menu />}
    </div>
  );
}

function TeamList({ teams, on, onPick, menu = false }) {
  return (
    <div className={menu ? "tr-menu" : "tr-teamlist"} role="listbox" aria-label="Trade with">
      {teams.map(t => (
        <button key={t.id} type="button" role="option" aria-selected={t === on} className={t === on ? "on" : ""} onClick={() => onPick(t)}>
          <TeamIcon team={t} size={26} /><span>{t.name}</span>
        </button>
      ))}
    </div>
  );
}

// One roster, every player a button: tap to put him in (or take him out of) the deal. MAX / AVG = this season.
// IR rows can't be picked: nobody on IR is traded, and dropping him frees no spot (IR doesn't count).
function Roster({ roster, chosen, onToggle, locked = [], nums }) {
  if (!roster?.length) return <p className="tr-empty">No players.</p>;
  return (
    <div className="tr-roster" role="table">
      <div className="tr-row tr-hrow" role="row"><span /><span /><span /><span className="n">MAX</span><span className="n">AVG</span></div>
      {roster.map(e => {
        const on = chosen.includes(e.id), off = locked.includes(e.id) || e.slot === "IR", n = nums?.[e.id];
        return (
          <button key={e.id} type="button" className={`tr-row${on ? " on" : ""}`} disabled={off} aria-pressed={on} onClick={() => onToggle(e.id)}>
            <span className="tr-slot">{SLOT[e.slot] || e.slot}</span>
            <Face e={e} size={30} />
            <span className="tr-who"><b>{e.name}</b><span>{meta(e)}</span></span>
            <span className="n">{num(n?.max)}</span><span className="n">{num(n?.avg)}</span>
          </button>
        );
      })}
    </div>
  );
}

// The roster check under step 2: each team after the deal, from the server (trades/check). Red ✗ = breaks the rule.
const NEED = [["G", "G"], ["F", "F"], ["C", "C"], ["TEAM", "TM"]];
function RosterCheck({ slots, sides, children }) {
  const max = slots ? Object.values(slots).reduce((a, b) => a + b, 0) : null;
  const mark = ok => (ok == null ? "" : ok ? "✓" : "✗");
  return (
    <div className="tr-check">
      <div className="tr-check-wrap">
        <table>
          <thead><tr><th>Roster check</th>{sides.map(x => <th key={x.team.id}>{x.team.name}</th>)}</tr></thead>
          <tbody>
            <tr><th>Players (max {max ?? "—"})</th>
              {sides.map(x => <td key={x.team.id} className={x.d && x.d.count > x.d.max ? "bad" : ""}>{x.d ? `${x.d.count}${x.d.count > x.d.max ? " ✗" : ""}` : ""}</td>)}</tr>
            {NEED.filter(([k]) => slots?.[k]).map(([k, l]) => (
              <tr key={k}><th>{l} (min 1)</th>
                {sides.map(x => <td key={x.team.id} className={x.d?.has?.[k] === false ? "bad" : ""}>{mark(x.d?.has?.[k])}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {sides.filter(x => x.d?.problem === "who").map(x => <p key={x.team.id} className="tr-check-err">{x.team.name}: {x.d.error}</p>)}
      {children}
    </div>
  );
}
const same = (a, b) => a.length === b.length && a.every(x => b.includes(x));
const Step = ({ n, title, children }) => (
  <div className="tr-step">
    <h2 className="tr-step-h"><span className="tr-step-n">{n}</span>{title}</h2>
    {children}
  </div>
);

const tstyle = team => ({ "--team": team?.color || "var(--surface-3)", "--on": textOnColor(team?.color) });
const shortDate = t => ctDateTime(t.updated_at).replace(/,.*$/, "");
// A player in a trade: cutout with a motion shadow in his NBA team's color, then a name plate with his season numbers
function Person({ e, w, h }) {
  const [first, last] = nameLines(e);
  return (
    <div className="tv-p" style={{ "--nba": NBA_TEAMS[e.nba_team]?.primary || "transparent" }}>
      <Face e={e} size={h} w={w} />
      <span className="tv-pn"><span className="tv-nm"><small>{first}</small><b><EntityLink id={e.id} name={last} /></b></span><span className="tv-pm">{meta(e)}</span>
        {e.stats && <span className="tv-st"><span><i>MAX</i> {num(e.stats.max)}</span><span><i>AVG</i> {num(e.stats.avg)}</span><span><i>GP</i> {e.stats.gp}</span></span>}</span>
    </div>
  );
}
function Drops({ list }) {
  return list?.length ? <span className="tv-drops"><i className="tx-sign drop" aria-label="drops">−</i>{list.map(e => e.name).join(", ")}</span> : null;
}
// Every status its own mark (2026-12-14): the medallion's icon, the slash's color / dash and the label's fill
const I = {
  swap: <path d="M4 8h13l-3.5-3.5M20 16H7l3.5 3.5" />,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  x: <path d="M6.5 6.5l11 11M17.5 6.5l-11 11" />,
  off: <><circle cx="12" cy="12" r="7.5" /><path d="M6.8 17.2L17.2 6.8" /></>,
  counter: <path d="M9 5L4.5 9.5 9 14M4.5 9.5H15a4.5 4.5 0 010 9h-3" />,
  shield: <path d="M12 3.2l-6.5 2.6v4.7c0 4 2.8 7.2 6.5 8.3 3.7-1.1 6.5-4.3 6.5-8.3V5.8z" />,
  shieldx: <><path d="M12 3.2l-6.5 2.6v4.7c0 4 2.8 7.2 6.5 8.3 3.7-1.1 6.5-4.3 6.5-8.3V5.8z" /><path d="M9.6 9.3l4.8 4.8M14.4 9.3l-4.8 4.8" /></>,
};
const ST = {
  approved: { label: ["Done"], icon: "check", cls: "done" },
  proposed: { label: ["Offered"], icon: "swap", cls: "open" },
  accepted: { label: ["Accepted", "to the commissioner"], icon: "shield", cls: "wait" },
  declined: { label: ["Declined"], icon: "x", cls: "no" },
  cancelled: { label: ["Cancelled"], icon: "off", cls: "off" },
  countered: { label: ["Countered"], icon: "counter", cls: "counter" },
  rejected: { label: ["Commissioner", "declined"], icon: "shieldx", cls: "veto" },
};
const SETUP_TESTS = new Set([1, 2, 3, 4, 5, 6, 7]);
const Icon = ({ k, size = 22 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{I[k]}</svg>
);
function StatusMark({ status }) {
  const st = ST[status] || ST.proposed;
  return <span className="tt-badge"><Icon k={st.icon} /></span>;
}

// The trade graphic (the "arena" look, 2026-12-14): each team's side in its own color, lit from above, left | right;
// a slash between them in the status's color with the date, the status mark and its label; the players each team gets
// stand on a dark band, centered in their side, each on a name plate. Buttons for whoever acts next go under it.
function TradeTile({ t, children }) {
  const st = ST[t.status] || ST.proposed;
  const side = (team, gets, drops, r) => (
    <div className={`tt-half${r ? " r" : ""}`} style={tstyle(team)}>
      <span className="tt-team"><TeamIcon team={team} size={28} /><b>{team.name}</b></span>
      <div className="tt-ps">{gets.map(e => <Person key={e.id} e={e} w={150} h={110} />)}</div>
      {drops?.length > 0 && <Drops list={drops} />}
    </div>
  );
  return (
    <article className={`tt st-${st.cls}`}>
      <div className="tt-tile">
        {side(t.from, t.get, t.from_drops)}
        <div className="tt-mid"><span className="tt-date">{shortDate(t)}</span><StatusMark status={t.status} /><span className="tt-label">{st.label.map(l => <span key={l}>{l}</span>)}</span></div>
        {side(t.to, t.give, t.to_drops, true)}
      </div>
      {children && <div className="tt-acts">{children}</div>}
    </article>
  );
}

export default function Trades() {
  const user = useCurrentUser();
  const [scenario] = useFantasyScenario();
  const [version, setVersion] = useState(0);
  const teams = useJson("teams", scenario, version);
  const list = useJson("trades", scenario, version);
  const nums = useCached(`${API}${API_BASE}/players/actual?scenario=${scenario}&window=season`)?.players;
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "league" ? "league" : "make";
  const setTab = t => { const p = new URLSearchParams(params); if (t === "league") p.set("tab", "league"); else p.delete("tab"); setParams(p, { replace: true }); };
  const [allOffers, setAllOffers] = useState(false);
  const settings = useJson("league/settings", scenario, 0)?.settings;
  const all = useMemo(() => teams || [], [teams]);
  const mine = user ? all.find(t => t.owner_user_id === user.discordId) : null;
  const [partnerId, setPartnerId] = useState(params.get("with") || "");
  const [reviewId, setReviewId] = useState(null);
  const [give, setGive] = useState([]);
  const [get, setGet] = useState([]);
  const [drops, setDrops] = useState([]);
  const [showDrops, setShowDrops] = useState(false);
  const [legal, setLegal] = useState(null);
  const [msg, setMsg] = useState(null);
  const stepsRef = useRef(null);
  const toggle = setter => id => setter(xs => (xs.includes(id) ? xs.filter(x => x !== id) : [...xs, id]));

  const trades = list?.trades || [];
  const incoming = trades.filter(t => t.status === "proposed" && mine && t.to?.id === mine.id);
  const outgoing = trades.filter(t => t.status === "proposed" && mine && t.from?.id === mine.id);
  const waiting = trades.filter(t => t.status === "accepted");
  // reviewing an offer for you: the proposer is locked in; their drops count only while the deal is unchanged
  const rv = reviewId != null ? incoming.find(t => t.id === reviewId) || null : null;
  const partner = rv ? all.find(t => t.id === rv.from.id) : all.find(t => (t.owner_user_id === partnerId || t.id === partnerId) && t !== mine);
  const changed = rv ? !(same(give, rv.get.map(e => e.id)) && same(get, rv.give.map(e => e.id))) : false;
  const theirDrops = rv && !changed ? (rv.from_drops || []).map(e => e.id) : [];

  const post = useCallback(async (path, body) => {
    setMsg(null);
    const r = await fetch(`${API}${API_BASE}/${path}?scenario=${scenario}`, {
      method: "POST", credentials: "include", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { setMsg({ error: true, text: d.detail || "That didn't work." }); return null; }
    return d;
  }, [scenario]);

  // live check of the deal on the table, both rosters (kept with the deal it was for)
  const offer = mine && partner
    ? JSON.stringify({ from_team: mine.id, to_team: partner.id, give, get, from_drops: drops, to_drops: theirDrops }) : null;
  useEffect(() => {
    if (!offer) return undefined;
    let live = true;
    fetch(`${API}${API_BASE}/trades/check?scenario=${scenario}`, {
      method: "POST", credentials: "include", headers: { "Content-Type": "application/json" }, body: offer,
    }).then(r => (r.ok ? r.json() : null)).then(d => { if (live) setLegal({ offer, partner: JSON.parse(offer).to_team, d }); });
    return () => { live = false; };
  }, [offer, scenario]);
  const legalNow = legal && legal.offer === offer ? legal.d : null;
  const checkShown = legalNow || (legal && partner && legal.partner === partner.id ? legal.d : null);  // last numbers until the new ones land

  const done = () => { setVersion(v => v + 1); window.dispatchEvent(new Event("trades-changed")); };
  const clear = () => { setGive([]); setGet([]); setDrops([]); setShowDrops(false); if (rv) { setReviewId(null); setPartnerId(""); } };
  const review = t => {
    setReviewId(t.id); setGive(t.get.map(e => e.id)); setGet(t.give.map(e => e.id)); setDrops([]); setShowDrops(false); setMsg(null);
    stepsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const send = async () => {
    if (!(await post("trades", { from_team: mine.id, to_team: partner.id, give, get, drops }))) return;
    const back = rv;
    if (back) await post(`trades/${back.id}/counter`, {});
    clear(); setMsg({ text: back ? "Sent back." : "Sent." }); done();
  };
  const answer = async action => {
    if (!(await post(`trades/${rv.id}/${action}`, action === "accept" ? { drops } : {}))) return;
    clear(); setMsg({ text: action === "accept" ? "Accepted." : "Declined." }); done();
  };
  const act = async (t, action, body) => { if (await post(`trades/${t.id}/${action}`, body)) done(); };
  const byId = Object.fromEntries([...(mine?.roster || []), ...(partner?.roster || [])].map(e => [e.id, e]));

  // League trades: Passed (approved) or All offers. Live trades 1–7 were the Oct 18 setup tests (all dead, none
  // approved): not shown (2026-12-14).
  const real = trades.filter(t => !(scenario === "live" && SETUP_TESTS.has(t.id)));
  const shown = allOffers ? real : real.filter(t => t.status === "approved");
  const others = all.filter(t => t !== mine);
  const dealList = ids => ids.map(i => byId[i]).filter(Boolean);
  const pickPartner = t => { setPartnerId(t.id); setGet([]); };

  // Send needs a deal, your side legal, and theirs fixable by their own drops (too many players is theirs to fix)
  const sendable = (give.length > 0 || get.length > 0) && !!legalNow?.from?.ok && !["who", "short"].includes(legalNow?.to?.problem);
  const acceptable = rv && !changed && !!legalNow?.from?.ok && !!legalNow?.to?.ok;
  const needDrops = legalNow ? legalNow.from.problem === "over" : false;

  return (
    <FantasyShell title="Trades" season={SEASON}>
      <div className="tr">
        <div className="tr-tabs" role="tablist">
          <button type="button" role="tab" aria-selected={tab === "make"} className={tab === "make" ? "on" : ""} onClick={() => setTab("make")}>Make a trade</button>
          <button type="button" role="tab" aria-selected={tab === "league"} className={tab === "league" ? "on" : ""} onClick={() => setTab("league")}>League trades</button>
        </div>
        {msg && <div className={`tr-msg${msg.error ? " error" : ""}`} role="status">{msg.text}</div>}

        {tab === "make" && <>
          {incoming.length > 0 && (
            <section className="tr-sec">
              <h2 className="tr-h">Offers for you</h2>
              <div className="tt-list">
                {incoming.map(t => (
                  <TradeTile key={t.id} t={t}>
                    {rv?.id === t.id
                      ? <button type="button" className="tr-btn" onClick={() => { clear(); setMsg(null); }}>Close</button>
                      : <button type="button" className="tr-btn primary" onClick={() => review(t)}>Review</button>}
                  </TradeTile>
                ))}
              </div>
            </section>
          )}

          {mine && (
            <section className="tr-sec tr-steps" ref={stepsRef}>
              <Step n="1" title={rv ? "Offer from" : "Trade with"}>
                {partner
                  ? <div className="tr-pick"><Plate team={partner} teams={others} onPick={rv ? undefined : pickPartner} /></div>
                  : <TeamList teams={others} onPick={pickPartner} />}
              </Step>

              {partner && <>
                <Step n="2" title="Players">
                  <div className="tr-face">
                    <div className="tr-side">
                      <Plate team={mine} />
                      <Roster roster={mine.roster} chosen={showDrops ? drops : give} nums={nums}
                        onToggle={showDrops ? toggle(setDrops) : toggle(setGive)} locked={showDrops ? give : drops} />
                    </div>
                    <div className="tr-side">
                      <Plate team={partner} />
                      <Roster roster={partner.roster} chosen={get} nums={nums} onToggle={toggle(setGet)} />
                    </div>
                  </div>
                  <div className="tr-deal">
                    <div className="tr-deal-cols">
                      <div className="tr-deal-col"><span className="tr-deal-l">You send</span>
                        {give.length ? <ul className="tr-dgets">{dealList(give).map(e => <li key={e.id}><Face e={e} size={26} />{e.name}</li>)}</ul> : <span className="tr-nobody">—</span>}
                        {drops.length > 0 && <span className="tr-ddrop">You drop {dealList(drops).map(e => e.name).join(", ")}</span>}</div>
                      <span className="tr-swap" aria-hidden="true">⇄</span>
                      <div className="tr-deal-col"><span className="tr-deal-l">You get</span>
                        {get.length ? <ul className="tr-dgets">{dealList(get).map(e => <li key={e.id}><Face e={e} size={26} />{e.name}</li>)}</ul> : <span className="tr-nobody">—</span>}
                        {theirDrops.length > 0 && <span className="tr-ddrop">{partner.name} drops {dealList(theirDrops).map(e => e.name).join(", ")}</span>}</div>
                    </div>
                    <RosterCheck slots={settings?.roster_slots} sides={[{ team: mine, d: checkShown?.from }, { team: partner, d: checkShown?.to }]}>
                      {(needDrops || drops.length > 0 || showDrops) && (
                        <button type="button" className={`tr-btn${showDrops ? " on" : ""}`} onClick={() => setShowDrops(x => !x)}>
                          {showDrops ? "Done" : drops.length ? `Drops (${drops.length})` : "Drop players"}
                        </button>
                      )}
                    </RosterCheck>
                  </div>
                </Step>

                <Step n="3" title={rv ? "Answer" : "Send"}>
                  {rv ? (
                    <div className="tr-deal-go">
                      <span className="tr-accept">
                        <button type="button" className={`tr-btn${changed ? "" : " primary"}`} disabled={!acceptable} onClick={() => answer("accept")}>Accept original proposal</button>
                        <span>Subject to commissioner approval</span>
                      </span>
                      <button type="button" className={`tr-btn${changed ? " primary" : ""}`} disabled={!changed || !sendable} onClick={send}>Send back trade proposal</button>
                      <button type="button" className="tr-btn" onClick={() => answer("decline")}>Decline trade</button>
                    </div>
                  ) : (
                    <div className="tr-deal-go">
                      <button type="button" className="tr-btn primary" disabled={!sendable} onClick={send}>Send trade proposal</button>
                      {(give.length > 0 || get.length > 0 || drops.length > 0) && <button type="button" className="tr-btn" onClick={() => { clear(); setMsg(null); }}>Clear</button>}
                    </div>
                  )}
                </Step>
              </>}
            </section>
          )}

          {waiting.length > 0 && (
            <section className="tr-sec">
              <h2 className="tr-h">Waiting for the commissioner</h2>
              <div className="tt-list">
                {waiting.map(t => (
                  <TradeTile key={t.id} t={t}>
                    {user?.isAdmin && <><button type="button" className="tr-btn primary" onClick={() => act(t, "approve")}>Approve</button>
                      <button type="button" className="tr-btn" onClick={() => act(t, "reject")}>Reject</button></>}
                    {!user?.isAdmin && mine && t.from?.id === mine.id && <button type="button" className="tr-btn" onClick={() => act(t, "cancel")}>Cancel</button>}
                  </TradeTile>
                ))}
              </div>
            </section>
          )}

          {outgoing.length > 0 && (
            <section className="tr-sec">
              <h2 className="tr-h">Your offers</h2>
              <div className="tt-list">
                {outgoing.map(t => <TradeTile key={t.id} t={t}><button type="button" className="tr-btn" onClick={() => act(t, "cancel")}>Cancel</button></TradeTile>)}
              </div>
            </section>
          )}
        </>}

        {tab === "league" && (
          <section className="tr-sec">
            <div className="tr-tabs sm" role="tablist">
              <button type="button" role="tab" aria-selected={!allOffers} className={!allOffers ? "on" : ""} onClick={() => setAllOffers(false)}>Passed</button>
              <button type="button" role="tab" aria-selected={allOffers} className={allOffers ? "on" : ""} onClick={() => setAllOffers(true)}>All offers</button>
            </div>
            {list === undefined ? <p className="tr-empty">Loading…</p>
              : shown.length === 0 ? <p className="tr-empty">{allOffers ? "No offers yet." : "No trades yet."}</p>
                : <div className="tt-list">{shown.map(t => <TradeTile key={t.id} t={t} />)}</div>}
          </section>
        )}
      </div>
    </FantasyShell>
  );
}
