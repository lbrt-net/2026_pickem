// Fantasy navigation, shared by FantasySidebar (sections + links) and
// FantasyShell (title + tabs). A link with `tabs` is a main page whose
// sub-pages show as tabs on the page; the sidebar keeps one entry for it,
// highlighted on any of its tabs.
import { isOn } from "./features";

const ALL_SECTIONS = [
  {
    label: "League",
    links: [
      { label: "Home", path: "" },
      { label: "Standings", path: "/standings", tabs: [
        { label: "Standings", path: "/standings" },
        { label: "Playoffs", path: "/playoffs", halfway: true },  // greyed out until half the regular season is done
      ] },
      { label: "Matchup", path: "/matchup" },
      { label: "NBA Games", path: "/games" },  // the real NBA games, day / week, with every fantasy player in them
    ],
  },
  {
    label: "Team Management",
    links: [
      { label: "Roster", path: "/team", tabs: [
        { label: "Lineup", path: "/team" },
        { label: "History", path: "/tenure" },
        { label: "Service Time", path: "/service-time" },  // every player's locked weeks (the roster lock record)
        { label: "Team Settings", path: "/team/settings" },
      ] },
      { label: "Players", path: "/players" },
      { label: "Trades", path: "/trades" },
      { label: "Transactions", path: "/transactions", tabs: [
        { label: "Fantasy Transactions", path: "/transactions" },
        { label: "Waiver Order", path: "/waiver-order" },
        { label: "Injury Updates", path: "/injuries" },
      ] },
    ],
  },
  {
    label: "Other",
    links: [
      // One link for the draft's three pages (/draft, /draft/room, /draft/results); it lands on the right one.
      { label: "Recap", path: "/recap" },
      { label: "Draft", path: "/draft" },
      { label: "Winnings", path: "/winnings" },
      { label: "Rules", path: "/scoring" },
      { label: "Projection Check", path: "/projection-check", admin: true },  // commissioner only
      { label: "Feed Log", path: "/feed-log", admin: true },                  // commissioner only: server → NBA feed
      { label: "League Settings", path: "/league-settings" },
    ],
  },
];

// Only pages switched on in features.js (a `disabled` link stays listed, greyed out and not clickable).
// A tab group left with one tab becomes a plain link.
export const SECTIONS = ALL_SECTIONS.map(section => ({
  ...section,
  links: section.links.filter(l => l.disabled || isOn(l.path)).map(l => {
    if (!l.tabs) return l;
    const tabs = l.tabs.filter(t => isOn(t.path));
    return tabs.length > 1 ? { ...l, tabs } : { label: l.label, path: l.path };
  }),
}));

// Is `link` the current page? Tab groups match any of their tabs exactly;
// other links also match their detail pages (e.g. /players/:id).
export function isLinkActive(link, base, pathname) {
  if (link.tabs) return link.tabs.some(t => pathname === base + t.path);
  if (link.path === "") return pathname === base;
  return pathname === base + link.path || pathname.startsWith(`${base}${link.path}/`);
}

// The tab group (main page) the current path belongs to, if any.
export function findTabGroup(base, pathname) {
  for (const section of SECTIONS) {
    for (const link of section.links) {
      if (link.tabs && isLinkActive(link, base, pathname)) return link;
    }
  }
  return null;
}
