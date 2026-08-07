import { Link } from "react-router-dom";
import { Scale, ShieldCheck, Globe, Mic } from "lucide-react";
import "./Home.css";

const features = [
  {
    icon: <Scale size={28} />,
    title: "Legal Document Analysis",
    description: "Upload Indian legal documents (FIRs, contracts, judgements) and get plain-language explanations.",
  },
  {
    icon: <ShieldCheck size={28} />,
    title: "100% Private & Local",
    description: "Everything runs on your own device. No data is sent to external servers.",
  },
  {
    icon: <Globe size={28} />,
    title: "Multilingual Support",
    description: "Understand legal content in Hindi, Tamil, Bengali, and 20+ Indian languages (coming soon).",
  },
  {
    icon: <Mic size={28} />,
    title: "Voice Interaction",
    description: "Ask questions by voice and hear answers read aloud in your preferred language (coming soon).",
  },
];

export default function Home() {
  return (
    <div className="home">
      {/* Hero */}
      <section className="hero">
        <div className="hero__badge">AI · Nyaya Setu · Multilingual</div>
        <h1 className="hero__title">
          Understand Your
          <span className="hero__title--gradient"> Legal Documents</span>
        </h1>
        <p className="hero__subtitle">
          An AI-powered assistant that reads Indian legal documents,
          explains them in plain language, and answers your questions —
          privately, locally, and for free.
        </p>
        <div className="hero__actions">
          <Link to="/upload" className="btn btn--primary" id="home-start-btn">
            Upload a Document
          </Link>
          <a
            href="https://github.com"
            className="btn btn--ghost"
            target="_blank"
            rel="noopener noreferrer"
          >
            View on GitHub
          </a>
        </div>
      </section>

      {/* Features */}
      <section className="features" aria-label="Key features">
        <h2 className="features__heading">What it does</h2>
        <div className="features__grid">
          {features.map((f) => (
            <div className="feature-card" key={f.title}>
              <div className="feature-card__icon">{f.icon}</div>
              <h3 className="feature-card__title">{f.title}</h3>
              <p className="feature-card__description">{f.description}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Privacy notice */}
      <aside className="privacy-notice" role="note">
        <ShieldCheck size={18} />
        <p>
          <strong>Privacy first.</strong> This tool processes your documents
          locally. No file content leaves your machine.
        </p>
      </aside>
    </div>
  );
}
