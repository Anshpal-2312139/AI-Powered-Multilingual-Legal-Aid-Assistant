import { FileText, ShieldCheck } from "lucide-react";
import AudioPlayer from "../ui/AudioPlayer";
import "./SummaryCard.css";

export default function SummaryCard({ type, confidence, summary, explanation, language = "English" }) {
  const confidencePercent = Math.round(confidence * 100);
  
  return (
    <div className="summary-card">
      <div className="summary-card__top">
        <div className="summary-card__icon-box">
          <FileText size={32} />
        </div>
        <div className="summary-card__meta">
          <h2 className="summary-card__type">{type}</h2>
          <div className="summary-card__confidence">
            <ShieldCheck size={16} />
            <span>{confidencePercent}% AI Confidence Match</span>
          </div>
        </div>
      </div>
      
      <div className="summary-card__content">
        <h3 className="section-title">
          Brief Summary 
          <AudioPlayer text={summary} language={language} />
        </h3>
        <p className="summary-text">{summary}</p>
        
        <h3 className="section-title">
          Detailed Explanation (Plain English)
          <AudioPlayer text={explanation} language={language} />
        </h3>
        <p className="explanation-text">{explanation}</p>
      </div>
    </div>
  );
}
