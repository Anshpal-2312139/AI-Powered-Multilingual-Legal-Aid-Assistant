import { BookOpen } from "lucide-react";
import "./RelevantLaws.css";

export default function RelevantLaws({ laws }) {
  if (!laws || laws.length === 0) return null;

  return (
    <div className="result-card relevant-laws">
      <div className="result-card__header">
        <BookOpen size={20} className="result-card__icon icon-indigo" />
        <h3 className="result-card__title">Relevant Laws & Context</h3>
      </div>
      
      <div className="laws-list">
        {laws.map((law, idx) => {
          let title = "";
          let desc = "";

          if (typeof law === "string") {
            const lawParts = law.split(":");
            title = lawParts[0];
            desc = lawParts.slice(1).join(":").trim() || law;
          } else {
            // Handle the Pydantic RelevantLawExplanation object
            title = law.legal_principle || "Relevant Law";
            desc = law.explanation || "";
          }
          
          return (
            <div key={idx} className="law-item">
              <div className="law-item__title">
                {title}
              </div>
              <div className="law-item__desc">
                {desc}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
