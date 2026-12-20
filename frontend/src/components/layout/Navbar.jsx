import { Link, useLocation } from "react-router-dom";
import { Scale, ArrowRight } from "lucide-react";
import "./Navbar.css";

export default function Navbar() {
  const { pathname } = useLocation();
  const isHome = pathname === "/";

  return (
    <nav className="navbar" aria-label="Main navigation">
      <div className="navbar__inner">
        <Link to="/" className="navbar__brand" id="navbar-brand">
          <span className="navbar__monogram" aria-hidden="true">
            <Scale size={18} />
          </span>
          <span className="navbar__brand-text">
            <span className="navbar__brand-name">Nyaya Setu</span>
            <span className="navbar__brand-sub">Legal Aid</span>
          </span>
        </Link>

        <div className="navbar__links">
          <Link
            to="/"
            className={`navbar__link ${isHome ? "navbar__link--active" : ""}`}
            id="nav-home"
          >
            Home
          </Link>
          {isHome && (
            <>
              <a href="#ask-ai-section" className="navbar__link">
                Ask AI
              </a>
              <a href="#capabilities" className="navbar__link">
                Capabilities
              </a>
            </>
          )}
          <Link
            to="/upload"
            className={`navbar__link ${pathname === "/upload" ? "navbar__link--active" : ""}`}
            id="nav-upload"
          >
            Upload
          </Link>
          <Link
            to="/benchmark"
            className={`navbar__link ${pathname === "/benchmark" ? "navbar__link--active" : ""}`}
            id="nav-benchmark"
          >
            Benchmark
          </Link>
        </div>

        <Link to="/upload" className="navbar__cta" id="nav-cta">
          <span>Analyze a Document</span>
          <ArrowRight size={15} aria-hidden="true" />
        </Link>
      </div>
    </nav>
  );
}
