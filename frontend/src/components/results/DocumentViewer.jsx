import { Eye } from "lucide-react";
import "./DocumentViewer.css";

export default function DocumentViewer({ extraction }) {
  if (!extraction || !extraction.pages) return null;

  return (
    <div className="document-viewer">
      <div className="document-viewer__header">
        <Eye size={18} className="document-viewer__icon" />
        <h3 className="document-viewer__title">Source Document Text</h3>
      </div>
      
      <div className="document-viewer__scroll">
        {extraction.pages.map((page) => (
          <div key={page.page_number} className="document-page">
            <div className="document-page__header">
              Page {page.page_number}
            </div>
            <div className="document-page__content">
              {page.has_text ? (
                <p>{page.text}</p>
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
