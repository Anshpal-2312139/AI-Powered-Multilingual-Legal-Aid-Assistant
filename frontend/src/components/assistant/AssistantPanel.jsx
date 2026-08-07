import React, { useState, useRef, useEffect } from 'react';
import { Send, FileSearch, HelpCircle, Map, Loader2, Mic, Square } from 'lucide-react';
import { askAssistant, transcribeAudio } from '../../services/api';
import AudioPlayer from '../ui/AudioPlayer';
import { useAudioRecorder } from '../../hooks/useAudioRecorder';
import './AssistantPanel.css';

export default function AssistantPanel({ documentId, language = "English", onShowEvidence }) {
  const [mode, setMode] = useState('ask');
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [transcriptError, setTranscriptError] = useState(null);
  const messagesEndRef = useRef(null);

  const { isRecording, startRecording, stopRecording, error: micError } = useAudioRecorder();

  const scrollToBottom = () => {
    if (messages.length > 0 || isLoading) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleModeChange = (newMode) => {
    setMode(newMode);
    setQuery('');
    
    // Automatically trigger 'guide' mode when selected
    if (newMode === 'guide') {
      handleSubmit(null, newMode, '');
    }
  };

  const getGuidePromptText = (lang) => {
    switch ((lang || "").toLowerCase()) {
      case 'hindi': return 'इस दस्तावेज़ के लिए एक संरचित मार्गदर्शिका उत्पन्न करें।';
      case 'tamil': return 'இந்த ஆவணத்திற்கான கட்டமைக்கப்பட்ட வழிகாட்டியை உருவாக்கவும்.';
      default: return `Generate a structured guide for this document in ${lang || 'English'}.`;
    }
  };

  const handleSubmit = async (e, currentMode = mode, currentQuery = query) => {
    if (e) e.preventDefault();
    
    if (currentMode !== 'guide' && !currentQuery.trim()) return;

    const userMessage = {
      id: Date.now(),
      type: 'user',
      mode: currentMode,
      text: currentMode === 'guide' ? getGuidePromptText(language) : currentQuery
    };

    setMessages(prev => [...prev, userMessage]);
    setQuery('');
    setIsLoading(true);

    try {
      const response = await askAssistant(documentId, currentMode, currentMessageText(currentMode, currentQuery), language);
      
      const assistantMessage = {
        id: Date.now() + 1,
        type: 'assistant',
        mode: currentMode,
        text: response.answer,
        sources: response.sources
      };
      
      setMessages(prev => [...prev, assistantMessage]);
    } catch (error) {
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        type: 'error',
        text: error.message || 'Failed to get response from assistant.'
      }]);
    } finally {
      setIsLoading(false);
    }
  };
  
  const currentMessageText = (currentMode, currentQuery) => {
     return currentMode === 'guide' ? '' : currentQuery;
  }

  const handleSourceClick = (source) => {
    if (onShowEvidence) {
      onShowEvidence(source);
    }
  };

  return (
    <div className="assistant-panel">
      <div className="assistant-header">
        <h3>AI Assistant</h3>
        <div className="assistant-modes">
          <button 
            className={`mode-btn ${mode === 'ask' ? 'active' : ''}`}
            onClick={() => handleModeChange('ask')}
            title="Ask Your Document"
          >
            <HelpCircle size={16} /> Ask
          </button>
          <button 
            className={`mode-btn ${mode === 'guide' ? 'active' : ''}`}
            onClick={() => handleModeChange('guide')}
            title="Guide Me"
          >
            <Map size={16} /> Guide
          </button>
          <button 
            className={`mode-btn ${mode === 'show' ? 'active' : ''}`}
            onClick={() => handleModeChange('show')}
            title="Show Me Where"
          >
            <FileSearch size={16} /> Show
          </button>
        </div>
      </div>

      <div className="assistant-messages">
        {messages.length === 0 && (
          <div className="assistant-empty">
            <p>Select a mode above to start interacting with your document.</p>
          </div>
        )}
        
        {messages.map((msg) => (
          <div key={msg.id} className={`message message-${msg.type}`}>
            <div className="message-content">
              {msg.type === 'assistant' && msg.mode === 'guide' ? (
                 <div dangerouslySetInnerHTML={{ __html: renderMarkdownSimple(msg.text) }} />
              ) : (
                 <p style={{ whiteSpace: "pre-wrap" }}>
                   {msg.text}
                 </p>
              )}
              {msg.type === 'assistant' && (
                <div style={{ marginTop: '8px' }}>
                  <AudioPlayer text={msg.text} language={language} />
                </div>
              )}
            </div>
            
            {msg.sources && msg.sources.length > 0 && (
              <div className="message-sources">
                <span className="sources-label">Sources:</span>
                {msg.sources.map((src, i) => (
                  <button 
                    key={i} 
                    className="source-chip"
                    onClick={() => handleSourceClick(src)}
                  >
                    Page {src.page_num}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
        
        {isLoading && (
          <div className="message message-assistant loading">
            <Loader2 className="spin" size={16} />
            <span>Thinking...</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {mode !== 'guide' && (
        <form className="assistant-input" onSubmit={(e) => handleSubmit(e)}>
          <div style={{ display: 'flex', flexDirection: 'column', flex: 1 }}>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={isTranscribing ? "Transcribing audio..." : (mode === 'ask' ? "Ask a question..." : "Enter a claim to verify...")}
              disabled={isLoading || isRecording || isTranscribing}
            />
            {(micError || transcriptError) && (
              <span style={{ color: 'red', fontSize: '0.8rem', marginTop: '4px' }}>
                {micError || transcriptError}
              </span>
            )}
          </div>
          <button 
            type="button" 
            className={`mic-button ${isRecording ? 'recording' : ''}`}
            onClick={async () => {
              if (isRecording) {
                const audioBlob = await stopRecording();
                if (audioBlob) {
                  setIsTranscribing(true);
                  setTranscriptError(null);
                  try {
                    const data = await transcribeAudio(audioBlob);
                    setQuery(data.text);
                  } catch (err) {
                    setTranscriptError("Failed to transcribe audio.");
                  } finally {
                    setIsTranscribing(false);
                  }
                }
              } else {
                startRecording();
              }
            }}
            disabled={isLoading || isTranscribing}
            title={isRecording ? "Stop Recording" : "Start Voice Input"}
            style={{
              background: isRecording ? '#ffebee' : 'none',
              color: isRecording ? '#f44336' : 'inherit',
              border: isRecording ? '1px solid #ffcdd2' : 'none',
            }}
          >
            {isRecording ? <Square size={18} /> : <Mic size={18} />}
          </button>
          <button type="submit" disabled={!query.trim() || isLoading || isRecording || isTranscribing}>
            <Send size={18} />
          </button>
        </form>
      )}
    </div>
  );
}

// Very basic markdown to HTML for the guide mode
function renderMarkdownSimple(text) {
  let html = text
    .replace(/^### (.*$)/gim, '<h4>$1</h4>')
    .replace(/^## (.*$)/gim, '<h3>$1</h3>')
    .replace(/^# (.*$)/gim, '<h2>$1</h2>')
    .replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/gim, '<em>$1</em>')
    .replace(/^- (.*$)/gim, '<li>$1</li>');
    
  // Wrap list items in ul
  html = html.replace(/(<li>.*<\/li>)/gis, '<ul>$1</ul>');
  
  // Cleanup extra uls
  html = html.replace(/<\/ul>\s*<ul>/g, '');
  
  // Newlines to br
  html = html.replace(/\n(?!<)/g, '<br/>');
  return html;
}
