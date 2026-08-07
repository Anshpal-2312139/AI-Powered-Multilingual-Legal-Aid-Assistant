import { CheckCircle, Loader, Circle, FileText, Cpu, Search, Gavel, FileCheck } from "lucide-react";
import "./ProcessingStepper.css";

const steps = [
  { id: 0, label: "Uploading Document", icon: <FileText size={20} /> },
  { id: 1, label: "Extracting Text", icon: <FileCheck size={20} /> },
  { id: 2, label: "Analyzing Document Structure", icon: <Cpu size={20} /> },
  { id: 3, label: "Retrieving Legal Context", icon: <Search size={20} /> },
  { id: 4, label: "Generating Explanations", icon: <Gavel size={20} /> }
];

export default function ProcessingStepper({ currentStep }) {
  return (
    <div className="processing-stepper">
      <div className="stepper-card">
        <h2>Processing Document</h2>
        <p className="stepper-subtitle">This may take a few moments. We are analyzing the text and referencing local law securely on your device.</p>
        
        <div className="steps-container">
          {steps.map((step) => {
            const isCompleted = currentStep > step.id;
            const isCurrent = currentStep === step.id;
            const isPending = currentStep < step.id;

            return (
              <div 
                key={step.id} 
                className={`step-item ${isCompleted ? 'step--completed' : ''} ${isCurrent ? 'step--current' : ''} ${isPending ? 'step--pending' : ''}`}
              >
                <div className="step-icon-wrapper">
                  {isCompleted ? (
                    <CheckCircle size={24} className="icon-success" />
                  ) : isCurrent ? (
                    <Loader size={24} className="icon-spin text-primary" />
                  ) : (
                    <Circle size={24} className="icon-muted" />
                  )}
                </div>
                
                <div className="step-content">
                  <div className="step-icon-inner">{step.icon}</div>
                  <span className="step-label">{step.label}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
