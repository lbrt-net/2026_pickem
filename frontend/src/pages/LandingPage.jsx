import { Link } from "react-router-dom";
import MainNav from "../components/shared/MainNav";
import "../landing.css";

const PLACES = [["/fantasy", "Fantasy"], ["/pickem", "Pick'em"], ["/stats/nba", "Stats"], ["/account", "User"]];

// Site home: the full logo, then one tile per product (a row on desktop, stacked full width on phones).
export default function LandingPage() {
  return (
    <>
      <MainNav />
      <main className="landing">
        <span className="brand-mark brand-logo landing-logo" role="img" aria-label="LBRT"><span /></span>
        <nav className="landing-tiles" aria-label="Sections">
          {PLACES.map(([to, name]) => <Link key={to} to={to} className="landing-tile">{name}</Link>)}
        </nav>
      </main>
    </>
  );
}
