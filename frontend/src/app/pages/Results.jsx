import { useState, useEffect, useRef } from "react";
import { useParams, Link } from "react-router-dom";
import { ArrowLeft, AlertTriangle, Globe } from "lucide-react";
import { analyzeDocument, extractDocument, translateAnalysis } from "../../services/api";
import ProcessingStepper from "../../components/layout/ProcessingStepper";
import Dashboard from "../../components/results/Dashboard";
import "./Results.css";

const LANGUAGES = [
  { code: "English", label: "English" },
  { code: "Hindi", label: "हिंदी (Hindi)" },
  { code: "Tamil", label: "தமிழ் (Tamil)" },
  { code: "Telugu", label: "తెలుగు (Telugu)" },
  { code: "Bengali", label: "বাংলা (Bengali)" },
  { code: "Marathi", label: "मराठी (Marathi)" }
];

export default function Results() {
  const { id } = useParams();
  
  const [status, setStatus] = useState("loading"); // loading, error, success
  const [errorMsg, setErrorMsg] = useState("");
  const [originalAnalysis, setOriginalAnalysis] = useState(null);
  const [displayAnalysis, setDisplayAnalysis] = useState(null);
  const [extractionData, setExtractionData] = useState(null);
  const [currentStep, setCurrentStep] = useState(2); // 0=Upload, 1=Extract, 2=Analyze
  
  // Translation State
  const [currentLanguage, setCurrentLanguage] = useState("English");
  const [isTranslating, setIsTranslating] = useState(false);
  const [translationsCache, setTranslationsCache] = useState({});

  const lastLoadedIdRef = useRef(null);

  useEffect(() => {
    if (!id || lastLoadedIdRef.current === id) {
      return;
    }
    lastLoadedIdRef.current = id;

    let timers = [];

    async function loadData() {
      setStatus("loading");
      setErrorMsg("");
      try {
        // Step 1: Ensure text is extracted so we can display the document viewer
        setCurrentStep(1);
        const extractRes = await extractDocument(id);
        setExtractionData(extractRes);
        
        // Step 2: Trigger LLM analysis
        setCurrentStep(2);
        
        // Progressively update stepper based on time since it's a single HTTP call
        timers = [
          setTimeout(() => setCurrentStep(3), 8000), // Retrieving Context
          setTimeout(() => setCurrentStep(4), 16000) // Generating Law Explanations
        ];

        const analysisRes = await analyzeDocument(id);
        setCurrentStep(5); // Complete
        
        setOriginalAnalysis(analysisRes);
        setDisplayAnalysis(analysisRes);
        setTranslationsCache({ English: analysisRes });
        setStatus("success");
      } catch (err) {
        console.error(err);
        setErrorMsg(err.message || "An error occurred during analysis.");
        setStatus("error");
      } finally {
        timers.forEach(clearTimeout);
      }
    }
    
    loadData();
  }, [id]);

  const handleLanguageChange = async (e) => {
    const newLang = e.target.value;
    setCurrentLanguage(newLang);

    if (translationsCache[newLang]) {
      setDisplayAnalysis(translationsCache[newLang]);
      return;
    }

    // Need to translate
    setIsTranslating(true);
    try {
      const translatedData = await translateAnalysis(originalAnalysis, newLang);
      setTranslationsCache(prev => ({ ...prev, [newLang]: translatedData }));
      setDisplayAnalysis(translatedData);
    } catch (err) {
      console.error("Translation error:", err);
      alert(`Failed to translate to ${newLang}. Showing English.`);
      setCurrentLanguage("English");
      setDisplayAnalysis(originalAnalysis);
    } finally {
      setIsTranslating(false);
    }
  };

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
        <div className="results-header__top">
          <Link to="/upload" className="back-link">
            <ArrowLeft size={16} />
            Upload New Document
          </Link>
          <div className="language-selector">
            <Globe size={16} />
            <select 
              value={currentLanguage} 
              onChange={handleLanguageChange}
              disabled={isTranslating}
            >
              {LANGUAGES.map(l => (
                <option key={l.code} value={l.code}>{l.label}</option>
              ))}
            </select>
            {isTranslating && <span className="translating-indicator">Translating...</span>}
          </div>
        </div>
        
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

      <Dashboard analysis={displayAnalysis} extraction={extractionData} language={currentLanguage} />
    </div>
  );
}
