import Dropzone from "../../components/upload/Dropzone";
import { Link } from "react-router-dom";
import { ArrowLeft, FileText } from "lucide-react";
import "./Upload.css";

export default function Upload() {
  return (
    <div className="upload-page">
      {/* Back link */}
      <Link to="/" className="back-link" id="upload-back-btn">
        <ArrowLeft size={16} />
        Back to Home
      </Link>

      {/* Header */}
      <header className="upload-page__header">
        <div className="upload-page__icon">
          <FileText size={32} />
        </div>
        <h1 className="upload-page__title">Upload Legal Document</h1>
        <p className="upload-page__subtitle">
          Upload an Indian legal document (FIR, contract, court order, etc.) to begin.
          Only <strong>PDF files up to 10 MB</strong> are supported.
          Your file is processed locally and never shared.
        </p>
      </header>

      {/* Dropzone */}
      <div className="upload-page__zone">
        <Dropzone />
      </div>
    </div>
  );
}
