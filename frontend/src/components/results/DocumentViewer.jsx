import React, { useEffect, useRef } from "react";
import { Eye } from "lucide-react";
import "./DocumentViewer.css";

export default function DocumentViewer({ extraction, highlightText }) {
  const containerRef = useRef(null);

  useEffect(() => {
    if (highlightText && containerRef.current) {
      // Find the highlighted element and scroll to it
      const highlightEl = containerRef.current.querySelector('.highlight');
      if (highlightEl) {
        highlightEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  }, [highlightText, extraction]);

  if (!extraction || !extraction.pages) return null;

  // Simple highlight function (case-insensitive substring match)
  const renderTextWithHighlights = (text) => {
    if (!highlightText) return text;
    
    // Simple naive highlighting: if the exact string exists, wrap it in a highlight span
    // For more complex highlighting, we'd need fuzzy matching since the LLM might slightly alter text.
    // For now, let's just do a basic indexOf.
    const lowerText = text.toLowerCase();
    const lowerHighlight = highlightText.toLowerCase();
    const index = lowerText.indexOf(lowerHighlight);
    
    if (index === -1) {
      // Fallback: try to find a matching sentence if the exact block isn't found
      const sentences = highlightText.split(/[.!?]/).filter(s => s.trim().length > 10);
      let matchSentence = null;
      for (const s of sentences) {
         const sIndex = lowerText.indexOf(s.trim().toLowerCase());
         if (sIndex !== -1) {
             matchSentence = s.trim();
             break;
         }
      }

      if (matchSentence) {
         const mIndex = lowerText.indexOf(matchSentence.toLowerCase());
         return (
          <>
            {text.substring(0, mIndex)}
            <span className="highlight" style={{ backgroundColor: 'rgba(234, 179, 8, 0.4)', borderRadius: '2px', padding: '0 2px' }}>
              {text.substring(mIndex, mIndex + matchSentence.length)}
            </span>
            {text.substring(mIndex + matchSentence.length)}
          </>
        );
      }
      return text;
    }

    return (
      <>
        {text.substring(0, index)}
        <span className="highlight" style={{ backgroundColor: 'rgba(234, 179, 8, 0.4)', borderRadius: '2px', padding: '0 2px' }}>
          {text.substring(index, index + highlightText.length)}
        </span>
        {text.substring(index + highlightText.length)}
      </>
    );
  };

  return (
    <div className="document-viewer">
      <div className="document-viewer__header">
        <Eye size={18} className="document-viewer__icon" />
        <h3 className="document-viewer__title">Source Document Text</h3>
      </div>
      
      <div className="document-viewer__scroll" ref={containerRef}>
        {extraction.pages.map((page) => (
          <div key={page.page_number} className="document-page">
            <div className="document-page__header">
              Page {page.page_number}
            </div>
            <div className="document-page__content">
              {page.has_text ? (
                <p style={{ whiteSpace: 'pre-wrap' }}>{renderTextWithHighlights(page.text)}</p>
              ) : (
                <em className="text-muted">No text extracted from this page.</em>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
