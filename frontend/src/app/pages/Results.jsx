import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { ArrowLeft, AlertTriangle } from "lucide-react";
import { analyzeDocument, extractDocument } from "../../services/api";
import ProcessingStepper from "../../components/layout/ProcessingStepper";
import Dashboard from "../../components/results/Dashboard";
import "./Results.css";

export default function Results() {
  const { id } = useParams();
  
  const [status, setStatus] = useState("loading"); // loading, error, success
  const [errorMsg, setErrorMsg] = useState("");
  const [analysisData, setAnalysisData] = useState(null);
  const [extractionData, setExtractionData] = useState(null);
  const [currentStep, setCurrentStep] = useState(2); // 0=Upload, 1=Extract, 2=Analyze

  useEffect(() => {
    async function loadData() {
      try {
        // Step 1: Ensure text is extracted so we can display the document viewer
        setCurrentStep(1);
        const extractRes = await extractDocument(id);
        setExtractionData(extractRes);
        
        // Step 2: Trigger LLM analysis
        setCurrentStep(2);
        
        // Progressively update stepper based on time since it's a single HTTP call
        const timers = [
          setTimeout(() => setCurrentStep(3), 8000), // Retrieving Context
          setTimeout(() => setCurrentStep(4), 16000) // Generating Law Explanations
        ];

        const analysisRes = await analyzeDocument(id);
        
        // Cleanup timers if it returns fast
        timers.forEach(clearTimeout);
        setCurrentStep(5); // Complete
        
        setAnalysisData(analysisRes);
        setStatus("success");
      } catch (err) {
        console.error(err);
        setErrorMsg(err.message || "An error occurred during analysis.");
        setStatus("error");
      }
    }
    
    if (id) {
      loadData();
    }
  }, [id]);

  if (status === "loading") {
    return (
      <div className="results-page">
        <ProcessingStepper currentStep={currentStep} />
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="results-page results-page--error">
        <div className="error-card">
          <AlertTriangle size={48} className="error-icon" />
          <h2>Analysis Failed</h2>
          <p>{errorMsg}</p>
          <Link to="/upload" className="btn btn--primary">Try Another Document</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="results-page">
      <header className="results-header">
        <Link to="/upload" className="back-link">
          <ArrowLeft size={16} />
          Upload New Document
        </Link>
        
        <div className="results-header__title">
          <h1>Document Analysis Results</h1>
          <span className="badge badge--success">AI-Powered</span>
        </div>
        
        <div className="disclaimer-banner">
          <AlertTriangle size={16} />
          <span>
            <strong>Disclaimer:</strong> This is an AI-generated analysis and does not constitute formal legal advice. 
            Always consult a qualified advocate for legal matters.
          </span>
        </div>
      </header>

      <Dashboard analysis={analysisData} extraction={extractionData} />
    </div>
  );
}
