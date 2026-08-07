import { Link, useLocation } from "react-router-dom";
import { Scale } from "lucide-react";
import "./Navbar.css";

export default function Navbar() {
  const { pathname } = useLocation();

  return (
    <nav className="navbar" aria-label="Main navigation">
      <div className="navbar__inner">
        <Link to="/" className="navbar__brand" id="navbar-brand">
          <Scale size={22} />
          <span>LegalAid AI</span>
        </Link>
        <div className="navbar__links">
          <Link
            to="/"
            className={`navbar__link ${pathname === "/" ? "navbar__link--active" : ""}`}
            id="nav-home"
          >
            Home
          </Link>
          <Link
            to="/upload"
            className={`navbar__link ${pathname === "/upload" ? "navbar__link--active" : ""}`}
            id="nav-upload"
          >
            Upload
          </Link>
        </div>
      </div>
    </nav>
  );
}
