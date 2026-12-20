import React, { useState } from "react";
import { FileText, Bot, CheckSquare, Briefcase } from "lucide-react";
import SummaryCard from "./SummaryCard";
import FactList from "./FactList";
import RelevantLaws from "./RelevantLaws";
import RiskAnalysisCard from "./RiskAnalysisCard";
import DocumentViewer from "./DocumentViewer";
import AssistantPanel from "../assistant/AssistantPanel";
import QuizPanel from "../quiz/QuizPanel";
import LawyerQuestionsPanel from "../lawyer/LawyerQuestionsPanel";
import "./Dashboard.css";

export default function Dashboard({ analysis, extraction, language }) {
  const [sidebarTab, setSidebarTab] = useState('assistant');
  const [highlightText, setHighlightText] = useState('');

  if (!analysis) return null;

  const {
    document_id,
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
    relevant_laws,
    risk_analysis,
    overall_risk_level,
    retrieval_attempts,
    filtered_out_chunks
  } = analysis;

  const handleShowEvidence = (source) => {
    // Switch to document viewer tab and pass down the highlight text
    setSidebarTab('document');
    setHighlightText(source.text);
  };

  React.useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  return (
    <div className="dashboard-grid">
      <div className="dashboard-main">
        <SummaryCard 
          type={document_type}
          confidence={classification_confidence}
          summary={short_summary}
          explanation={detailed_explanation}
          language={language || 'English'}
        />

        <RiskAnalysisCard
          risks={risk_analysis || []}
          overallRiskLevel={overall_risk_level || "none"}
          retrievalAttempts={retrieval_attempts || 0}
          filteredOutChunks={filtered_out_chunks || 0}
          onShowEvidence={handleShowEvidence}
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

      <div className="dashboard-sidebar-container">
        <div className="sidebar-tabs">
          <button 
            className={`sidebar-tab ${sidebarTab === 'document' ? 'active' : ''}`}
            onClick={() => setSidebarTab('document')}
          >
            <FileText size={16} /> Document
          </button>
          <button 
            className={`sidebar-tab ${sidebarTab === 'assistant' ? 'active' : ''}`}
            onClick={() => setSidebarTab('assistant')}
          >
            <Bot size={16} /> AI Assistant
          </button>
          <button 
            className={`sidebar-tab ${sidebarTab === 'quiz' ? 'active' : ''}`}
            onClick={() => setSidebarTab('quiz')}
          >
            <CheckSquare size={16} /> Check Understanding
          </button>
          <button 
            className={`sidebar-tab ${sidebarTab === 'lawyer' ? 'active' : ''}`}
            onClick={() => setSidebarTab('lawyer')}
          >
            <Briefcase size={16} /> Ask Lawyer
          </button>
        </div>
        
        <div className="sidebar-content">
          <div style={{ display: sidebarTab === 'document' ? 'block' : 'none', height: '100%' }}>
            <DocumentViewer extraction={extraction} highlightText={highlightText} />
          </div>
          <div style={{ display: sidebarTab === 'assistant' ? 'block' : 'none', height: '100%' }}>
            <AssistantPanel 
              documentId={document_id} 
              language={language || 'English'}
              onShowEvidence={handleShowEvidence} 
            />
          </div>
          <div style={{ display: sidebarTab === 'quiz' ? 'block' : 'none', height: '100%' }}>
            <QuizPanel 
              documentId={document_id} 
              language={language || 'English'}
              onShowEvidence={handleShowEvidence} 
            />
          </div>
          <div style={{ display: sidebarTab === 'lawyer' ? 'block' : 'none', height: '100%' }}>
            <LawyerQuestionsPanel 
              documentId={document_id} 
              language={language || 'English'}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
