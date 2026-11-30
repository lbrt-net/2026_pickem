import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import useCurrentUser from "../../hooks/useCurrentUser";
import useFantasyScenario from "../../hooks/useFantasyScenario";
import { SECTIONS, isLinkActive } from "./nav";
import { seasonOf, API_BASE } from "./data";
import { API } from "../../utils/helpers";
import "../shared/nav.css";

// Product-specific navigation only — home link, season selector, and the
// user dropdown live in the top bar (FantasyShell -> MainNav), not here.
// Rendered inside MainNav's menu drawer, which owns positioning/open state.
// Sections and links are defined in nav.js (shared with FantasyShell's tabs).

// Admin-only, 2025-26 test league: a link to its replay controls. (The 2026-27 sandbox switcher was removed 2026-11-08.)
function ReplayLink({ season }) {
  const [scenario] = useFantasyScenario();
  if (scenario !== "replay") return null;
  return (
    <div className="side-nav-footer">
      <Link to={`/fantasy/${season}/replay`} style={{ fontSize: 12 }}>Replay controls &rarr;</Link>
    </div>
  );
}

// Trades waiting on you (2026-11-29): offers made to your team (accept / decline / counter) and, for the commissioner,
// accepted trades to approve or reject. Re-counted on every page change and when the Trades page acts ("trades-changed").
function useTradeDecisions(user) {
  const [scenario] = useFantasyScenario();
  const location = useLocation();
  const [n, setN] = useState(0);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const on = () => setTick(t => t + 1);
    window.addEventListener("trades-changed", on);
    return () => window.removeEventListener("trades-changed", on);
  }, []);
  useEffect(() => {
    if (!user) return;
    let live = true;
    fetch(`${API}${API_BASE}/trades?scenario=${scenario}`, { credentials: "include" })
      .then(r => (r.ok ? r.json() : null)).catch(() => null)
      .then(d => {
        if (!live || !d) return;
        const ts = d.trades || [];
        setN(ts.filter(t => t.status === "proposed" && t.to?.owner_user_id === user.discordId).length
          + (user.isAdmin ? ts.filter(t => t.status === "accepted").length : 0));
      });
    return () => { live = false; };
  }, [user, scenario, location.pathname, tick]);
  return user ? n : 0;
}

export default function FantasySidebar() {
  const location = useLocation();
  const user = useCurrentUser();
  const season = seasonOf(location.pathname);
  const base = `/fantasy/${season}`;
  const tradeCount = useTradeDecisions(user);

  return (
    <nav className="side-nav" aria-label="Fantasy">
      {SECTIONS.map(section => (
        <div key={section.label} style={{ display: "contents" }}>
          <div className="side-nav-section">{section.label}</div>
          {section.links.map(link => {
            if (link.admin && !user?.isAdmin) return null;  // commissioner-only pages (Projection Check)
            if (link.disabled) return <span key={link.path} className="side-nav-link disabled" aria-disabled="true">{link.label}</span>;
            const active = isLinkActive(link, base, location.pathname);
            return (
              <Link key={link.path} to={`${base}${link.path}`}
                className={`side-nav-link${active ? " active" : ""}`}
                aria-current={active ? "page" : undefined}>
                {link.label}
                {link.path === "/trades" && tradeCount > 0 && <span className="side-nav-count" aria-label={`${tradeCount} trade decision${tradeCount === 1 ? "" : "s"} waiting`}>{tradeCount}</span>}
              </Link>
            );
          })}
        </div>
      ))}
      {user?.isAdmin && <ReplayLink season={season} />}
    </nav>
  );
}
