import { Users, Calendar, IndianRupee, AlertCircle, CheckSquare, Briefcase, AlertTriangle, Book } from "lucide-react";
import "./FactList.css";

const icons = {
  "users": Users,
  "calendar": Calendar,
  "rupee": IndianRupee,
  "alert-circle": AlertCircle,
  "check-square": CheckSquare,
  "briefcase": Briefcase,
  "alert-triangle": AlertTriangle,
  "book": Book
};

export default function FactList({ title, items, icon, type = "default", fullWidth = false }) {
  if (!items || items.length === 0) return null;

  const IconComponent = icons[icon] || AlertCircle;
  
  const typeClass = type === "warning" ? "fact-list--warning" : "";
  const widthClass = fullWidth ? "fact-list--full" : "";

  return (
    <div className={`result-card fact-list ${typeClass} ${widthClass}`}>
      <div className="result-card__header">
        <IconComponent size={20} className="result-card__icon" />
        <h3 className="result-card__title">{title}</h3>
      </div>
      
      <ul className="fact-list__items">
        {items.map((item, i) => (
          <li key={i} className="fact-list__item">
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}
