import React, { useState } from 'react';
import { HelpCircle, RefreshCw, CheckCircle, XCircle } from 'lucide-react';
import { generateQuiz, evaluateQuiz } from '../../services/api';
import './QuizPanel.css';

export default function QuizPanel({ documentId, language, onShowEvidence }) {
  const [quizState, setQuizState] = useState('initial'); // 'initial', 'generating', 'playing', 'evaluating', 'results'
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

  const handleGenerate = async () => {
    setQuizState('generating');
    setError(null);
    setAnswers({});
    setResults(null);
    
    try {
      const data = await generateQuiz(documentId, language);
      setQuestions(data.questions);
      setQuizState('playing');
    } catch (err) {
      setError(err.message || 'Failed to generate check.');
      setQuizState('initial');
    }
  };

  const handleOptionSelect = (qId, oId) => {
    setAnswers(prev => ({
      ...prev,
      [qId]: oId
    }));
  };

  const handleSubmit = async () => {
    // Ensure all answered
    if (Object.keys(answers).length < questions.length) {
      setError("Please answer all questions before submitting.");
      return;
    }

    setQuizState('evaluating');
    setError(null);
    try {
      const data = await evaluateQuiz(documentId, answers);
      setResults(data);
      setQuizState('results');
    } catch (err) {
      setError(err.message || 'Failed to evaluate check.');
      setQuizState('playing');
    }
  };

  const renderOptionStatus = (qId, optionId, resultInfo) => {
    if (quizState !== 'results') return '';
    
    if (resultInfo.correct_option_id === optionId) {
      return 'correct';
    }
    if (resultInfo.selected_option_id === optionId && !resultInfo.is_correct) {
      return 'incorrect';
    }
    return '';
  };

  return (
    <div className="quiz-panel">
      <div className="quiz-header">
        <h3>Check My Understanding</h3>
      </div>

      <div className="quiz-content">
        {quizState === 'initial' && (
          <div className="quiz-center-box">
            <HelpCircle size={48} className="icon-pulse" />
            <p>Verify your understanding of the document.</p>
            <button className="primary-btn" onClick={handleGenerate}>
              Generate Check
            </button>
            {error && <p className="quiz-error">{error}</p>}
          </div>
        )}

        {(quizState === 'generating' || quizState === 'evaluating') && (
          <div className="quiz-center-box">
            <RefreshCw size={48} className="icon-spin" />
            <p>{quizState === 'generating' ? 'Generating 5 document-specific questions...' : 'Evaluating your answers...'}</p>
          </div>
        )}

        {(quizState === 'playing' || quizState === 'results') && (
          <div className="quiz-questions">
            {quizState === 'results' && results && (
              <div className="quiz-score-card">
                <h2>Score: {results.score} / {results.total}</h2>
                <p>{results.score >= 4 ? 'Great job! You have a solid understanding of the critical facts.' : 'Review the explanations below for the facts you missed.'}</p>
              </div>
            )}

            {questions.map((q, index) => {
              const resultInfo = results?.results.find(r => r.question_id === q.id);

              return (
                <div key={q.id} className="quiz-question-card">
                  <h4>{index + 1}. {q.question}</h4>
                  
                  <div className="quiz-options">
                    {q.options.map(opt => (
                      <label 
                        key={opt.id} 
                        className={`quiz-option ${renderOptionStatus(q.id, opt.id, resultInfo)}`}
                      >
                        <input 
                          type="radio" 
                          name={q.id} 
                          value={opt.id}
                          checked={answers[q.id] === opt.id}
                          onChange={() => handleOptionSelect(q.id, opt.id)}
                          disabled={quizState === 'results'}
                        />
                        <span className="option-text">{opt.text}</span>
                        {quizState === 'results' && renderOptionStatus(q.id, opt.id, resultInfo) === 'correct' && <CheckCircle size={16} className="icon-correct" />}
                        {quizState === 'results' && renderOptionStatus(q.id, opt.id, resultInfo) === 'incorrect' && <XCircle size={16} className="icon-incorrect" />}
                      </label>
                    ))}
                  </div>

                  {quizState === 'results' && resultInfo && !resultInfo.is_correct && (
                    <div className="quiz-explanation">
                      <h5>Explain What I Missed:</h5>
                      <p>{resultInfo.explanation}</p>
                      <button 
                        className="evidence-btn"
                        onClick={() => onShowEvidence({ page_num: resultInfo.evidence_page_num, text: resultInfo.evidence_snippet })}
                      >
                        Show Evidence (Page {resultInfo.evidence_page_num})
                      </button>
                    </div>
                  )}
                </div>
              );
            })}

            {error && <p className="quiz-error">{error}</p>}

            <div className="quiz-actions">
              {quizState === 'playing' && (
                <button className="primary-btn submit-btn" onClick={handleSubmit}>
                  Submit Answers
                </button>
              )}
              {quizState === 'results' && (
                <button className="secondary-btn" onClick={handleGenerate}>
                  <RefreshCw size={16} /> Retry / Generate New
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
