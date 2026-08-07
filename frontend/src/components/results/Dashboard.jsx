import React from "react";
import SummaryCard from "./SummaryCard";
import FactList from "./FactList";
import RelevantLaws from "./RelevantLaws";
import DocumentViewer from "./DocumentViewer";
import "./Dashboard.css";

export default function Dashboard({ analysis, extraction }) {
  if (!analysis) return null;

  const {
    document_type,
    classification_confidence,
    short_summary,
    detailed_explanation,
    parties,
    important_dates,
    amounts,
    issues_or_allegations,
    obligations,
    required_actions,
    attention_points,
    difficult_terms,
    relevant_laws
  } = analysis;

  return (
    <div className="dashboard-grid">
      <div className="dashboard-main">
        <SummaryCard 
          type={document_type}
          confidence={classification_confidence}
          summary={short_summary}
          explanation={detailed_explanation}
        />
        
        <div className="dashboard-row">
          <FactList title="Parties Involved" items={parties?.map(p => p.fact || p)} icon="users" />
          <FactList title="Important Dates" items={important_dates?.map(d => d.fact || d)} icon="calendar" />
          <FactList title="Key Amounts" items={amounts?.map(a => a.fact || a)} icon="rupee" />
        </div>

        <FactList 
          title="Issues & Allegations" 
          items={issues_or_allegations?.map(i => i.fact || i)} 
          icon="alert-circle" 
          fullWidth
        />

        <div className="dashboard-row">
          <FactList title="Obligations" items={obligations?.map(o => o.fact || o)} icon="check-square" />
          <FactList title="Required Actions" items={required_actions?.map(r => r.fact || r)} icon="briefcase" />
        </div>

        <FactList 
          title="Attention Points" 
          items={attention_points} 
          icon="alert-triangle"
          type="warning"
          fullWidth
        />

        <RelevantLaws laws={relevant_laws} />

        {difficult_terms && difficult_terms.length > 0 && (
          <FactList 
            title="Legal Terms Dictionary" 
            items={difficult_terms.map(t => `${t.term}: ${t.simple_explanation || t.explanation}`)} 
            icon="book"
            fullWidth
          />
        )}
      </div>

      <div className="dashboard-sidebar">
        <DocumentViewer extraction={extraction} />
      </div>
    </div>
  );
}
