import React, { useState, useEffect } from 'react';
import { generateLawyerQuestions } from '../../services/api';
import { Loader2, AlertTriangle, MessageSquare, ChevronDown, ChevronUp } from 'lucide-react';
import AudioPlayer from '../ui/AudioPlayer';
import './LawyerQuestionsPanel.css';

export default function LawyerQuestionsPanel({ documentId, language = 'English' }) {
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [expandedGroups, setExpandedGroups] = useState({});

  useEffect(() => {
    // Reset data when document or language changes
    setData(null);
    setError(null);
  }, [documentId, language]);

  const loadQuestions = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await generateLawyerQuestions(documentId, language);
      setData(response);
      
      // Expand all groups by default
      const initialExpanded = {};
      response.groups.forEach((g, idx) => {
        initialExpanded[idx] = true;
      });
      setExpandedGroups(initialExpanded);
      
    } catch (err) {
      setError(err.message || 'Failed to generate questions. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const toggleGroup = (index) => {
    setExpandedGroups(prev => ({
      ...prev,
      [index]: !prev[index]
    }));
  };

  if (!data && !isLoading && !error) {
    return (
      <div className="lawyer-panel-empty">
        <MessageSquare size={48} className="empty-icon" />
        <h3>Questions for Your Lawyer</h3>
        <p>Generate a structured list of important questions you should ask a legal professional about this document.</p>
        <button onClick={loadQuestions} className="generate-btn">
          Generate Questions
        </button>
      </div>
    );
  }

  return (
    <div className="lawyer-panel">
      <div className="lawyer-disclaimer">
        <AlertTriangle size={24} className="disclaimer-icon" />
        <div>
          <h4>Important Disclaimer</h4>
          <p>This tool does not provide legal advice. These questions are generated to help you have a more productive conversation with a qualified legal professional.</p>
        </div>
      </div>

      {isLoading && (
        <div className="lawyer-loading">
          <Loader2 className="spin" size={32} />
          <p>Analyzing document to generate targeted questions...</p>
        </div>
      )}

      {error && (
        <div className="lawyer-error">
          <p>{error}</p>
          <button onClick={loadQuestions}>Try Again</button>
        </div>
      )}

      {data && (
        <div className="lawyer-questions-container">
          <div className="lawyer-actions">
            <button onClick={loadQuestions} className="regenerate-btn" disabled={isLoading}>
              {isLoading ? 'Regenerating...' : 'Regenerate in Current Language'}
            </button>
          </div>
          
          {data.groups.map((group, gIdx) => (
            <div key={gIdx} className="question-group">
              <div 
                className="question-group-header"
                onClick={() => toggleGroup(gIdx)}
              >
                <h3>{group.topic}</h3>
                {expandedGroups[gIdx] ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
              </div>
              
              {expandedGroups[gIdx] && (
                <div className="question-group-content">
                  {group.questions.map((q, qIdx) => (
                    <div key={qIdx} className="question-item">
                      <div className="question-text">
                        <strong>Q: {q.question_text}</strong>
                        <AudioPlayer text={q.question_text} language={language} />
                      </div>
                      <div className="question-reason">
                        <em>Why this matters:</em> {q.reason}
                        <AudioPlayer text={q.reason} language={language} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
