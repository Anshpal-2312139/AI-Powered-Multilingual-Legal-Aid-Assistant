import React from "react";
import { ShieldAlert, AlertTriangle, Info, CheckCircle2, FileSearch } from "lucide-react";
import "./RiskAnalysisCard.css";

const SEVERITY_META = {
  high: { label: "High Risk", icon: ShieldAlert },
  medium: { label: "Medium Risk", icon: AlertTriangle },
  low: { label: "Low Risk", icon: Info },
  none: { label: "No Major Risks", icon: CheckCircle2 },
};

export default function RiskAnalysisCard({
  risks = [],
  overallRiskLevel = "none",
  retrievalAttempts = 0,
  filteredOutChunks = 0,
  onShowEvidence,
}) {
  const level = SEVERITY_META[overallRiskLevel] ? overallRiskLevel : "none";
  const overall = SEVERITY_META[level];
  const OverallIcon = overall.icon;

  const counts = {
    high: risks.filter((r) => r.severity === "high").length,
    medium: risks.filter((r) => r.severity === "medium").length,
    low: risks.filter((r) => r.severity === "low").length,
  };

  return (
    <section className={`result-card risk-card risk-card--${level}`} aria-labelledby="risk-analysis-title">
      <div className="risk-card__header">
        <div className="risk-card__title-group">
          <OverallIcon size={20} className="risk-card__icon" aria-hidden="true" />
          <h3 id="risk-analysis-title" className="result-card__title">
            Explainable Legal Risk Analysis
          </h3>
        </div>
        <span className={`risk-badge risk-badge--${level}`}>
          {overall.label}
        </span>
      </div>

      {risks.length === 0 ? (
        <p className="risk-card__empty">
          No clause-level risks were flagged directly from the text. Always have a
          qualified lawyer review operative legal agreements before signing.
        </p>
      ) : (
        <>
          <div className="risk-summary-strip" aria-label="Risk severity counts">
            <span className="risk-count risk-count--high">
              <strong>{counts.high}</strong> High
            </span>
            <span className="risk-count risk-count--medium">
              <strong>{counts.medium}</strong> Medium
            </span>
            <span className="risk-count risk-count--low">
              <strong>{counts.low}</strong> Low
            </span>
          </div>

          <div className="risk-list">
            {risks.map((flag, idx) => {
              const meta = SEVERITY_META[flag.severity] || SEVERITY_META.low;
              const FlagIcon = meta.icon;
              return (
                <article className={`risk-item risk-item--${flag.severity}`} key={`${flag.clause_title}-${idx}`}>
                  <div className="risk-item__top">
                    <div className="risk-item__heading">
                      <FlagIcon size={16} aria-hidden="true" />
                      <h4>{flag.clause_title}</h4>
                    </div>
                    <div className="risk-item__meta">
                      {flag.category && (
                        <span className="risk-item__category">{flag.category}</span>
                      )}
                      <span className={`risk-badge risk-badge--${flag.severity}`}>
                        {meta.label}
                      </span>
                    </div>
                  </div>

                  <p className="risk-item__explanation">{flag.explanation}</p>

                  {flag.evidence_quote && (
                    <blockquote className="risk-item__quote">
                      “{flag.evidence_quote}”
                      {flag.page_number ? <cite> — Page {flag.page_number}</cite> : null}
                    </blockquote>
                  )}

                  <div className="risk-item__footer">
                    {flag.recommended_action && (
                      <p className="risk-item__action">
                        <strong>Suggested check:</strong> {flag.recommended_action}
                      </p>
                    )}
                    {flag.evidence_quote && onShowEvidence && (
                      <button
                        type="button"
                        className="risk-item__evidence-btn"
                        onClick={() => onShowEvidence({ text: flag.evidence_quote })}
                      >
                        <FileSearch size={13} aria-hidden="true" />
                        <span>View in Document</span>
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </>
      )}

      {retrievalAttempts > 0 && (
        <div className="rag-verify-strip">
          <span>
            <strong>Iterative Retrieval Correction:</strong> {retrievalAttempts}{" "}
            retrieval {retrievalAttempts === 1 ? "attempt" : "attempts"} ·{" "}
            {filteredOutChunks} low-relevance or redundant{" "}
            {filteredOutChunks === 1 ? "passage" : "passages"} filtered out before grounding.
          </span>
        </div>
      )}
    </section>
  );
}
