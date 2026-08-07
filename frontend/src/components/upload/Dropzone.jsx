/**
 * Dropzone — drag-and-drop + file-picker upload component.
 *
 * States: idle → dragging → uploading (with progress) → success | error
 */

import { useState, useRef, useCallback } from "react";
import { UploadCloud, FileText, CheckCircle, XCircle, Loader, Type, AlertTriangle } from "lucide-react";
import { validateFile, formatBytes } from "../../utils/fileValidation";
import { uploadDocument, extractDocument } from "../../services/api";
import "./Dropzone.css";

const STATUS = {
  IDLE: "idle",
  DRAGGING: "dragging",
  UPLOADING: "uploading",
  SUCCESS: "success",
  ERROR: "error",
};

export default function Dropzone() {
  const [status, setStatus] = useState(STATUS.IDLE);
  const [progress, setProgress] = useState(0);
  const [selectedFile, setSelectedFile] = useState(null);
  const [validationError, setValidationError] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState(null);
  
  // Phase 2 Extraction State
  const [isExtracting, setIsExtracting] = useState(false);
  const [extractionResult, setExtractionResult] = useState(null);
  const [extractionError, setExtractionError] = useState(null);

  const inputRef = useRef(null);

  // ── Helpers ──────────────────────────────────────────────────────────────

  const reset = () => {
    setStatus(STATUS.IDLE);
    setProgress(0);
    setSelectedFile(null);
    setValidationError(null);
    setUploadResult(null);
    setUploadError(null);
    setExtractionResult(null);
    setExtractionError(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  const handleFile = useCallback(async (file) => {
    setSelectedFile(file);
    setValidationError(null);
    setUploadError(null);
    setUploadResult(null);
    setExtractionResult(null);
    setExtractionError(null);

    // Client-side validation
    const err = validateFile(file);
    if (err) {
      setValidationError(err);
      setStatus(STATUS.ERROR);
      return;
    }

    // Upload
    setStatus(STATUS.UPLOADING);
    setProgress(0);
    try {
      const result = await uploadDocument(file, setProgress);
      setUploadResult(result);
      setStatus(STATUS.SUCCESS);
    } catch (e) {
      setUploadError(e.message);
      setStatus(STATUS.ERROR);
    }
  }, []);

  const handleExtract = async () => {
    if (!uploadResult?.document_id) return;
    
    setIsExtracting(true);
    setExtractionError(null);
    
    try {
      const result = await extractDocument(uploadResult.document_id);
      setExtractionResult(result);
    } catch (e) {
      setExtractionError(e.message);
    } finally {
      setIsExtracting(false);
    }
  };

  // ── Drag events ──────────────────────────────────────────────────────────

  const onDragOver = (e) => {
    e.preventDefault();
    if (status !== STATUS.UPLOADING) setStatus(STATUS.DRAGGING);
  };

  const onDragLeave = (e) => {
    e.preventDefault();
    if (status === STATUS.DRAGGING) setStatus(STATUS.IDLE);
  };

  const onDrop = (e) => {
    e.preventDefault();
    if (status === STATUS.UPLOADING) return;
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  // ── File picker ───────────────────────────────────────────────────────────

  const onInputChange = (e) => {
    const file = e.target.files[0];
    if (file) handleFile(file);
  };

  // ── Render helpers ────────────────────────────────────────────────────────

  const zoneClass = [
    "dropzone",
    status === STATUS.DRAGGING ? "dropzone--dragging" : "",
    status === STATUS.SUCCESS ? "dropzone--success" : "",
    status === STATUS.ERROR ? "dropzone--error" : "",
    status === STATUS.UPLOADING ? "dropzone--uploading" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="dropzone-wrapper">
      {/* ── Drop zone ── */}
      <div
        className={zoneClass}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        onClick={() => status !== STATUS.UPLOADING && inputRef.current?.click()}
        role="button"
        aria-label="Upload legal document"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
        id="upload-dropzone"
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf"
          className="dropzone__input"
          onChange={onInputChange}
          id="upload-file-input"
          aria-label="Select PDF file"
        />

        {/* ── IDLE ── */}
        {status === STATUS.IDLE && (
          <div className="dropzone__inner">
            <UploadCloud size={48} className="dropzone__icon" />
            <p className="dropzone__title">Drag &amp; drop your PDF here</p>
            <p className="dropzone__subtitle">or click to browse files</p>
            <span className="dropzone__hint">Supported: PDF · Max 10 MB</span>
          </div>
        )}

        {/* ── DRAGGING ── */}
        {status === STATUS.DRAGGING && (
          <div className="dropzone__inner">
            <UploadCloud size={48} className="dropzone__icon dropzone__icon--pulse" />
            <p className="dropzone__title">Drop to upload</p>
          </div>
        )}

        {/* ── UPLOADING ── */}
        {status === STATUS.UPLOADING && (
          <div className="dropzone__inner" onClick={(e) => e.stopPropagation()}>
            <Loader size={40} className="dropzone__icon dropzone__icon--spin" />
            <p className="dropzone__title">Uploading…</p>
            <p className="dropzone__subtitle">{selectedFile?.name}</p>
            <div className="progress-bar" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
              <div className="progress-bar__fill" style={{ width: `${progress}%` }} />
            </div>
            <span className="dropzone__hint">{progress}%</span>
          </div>
        )}

        {/* ── SUCCESS ── */}
        {status === STATUS.SUCCESS && (
          <div className="dropzone__inner" onClick={(e) => e.stopPropagation()}>
            <CheckCircle size={48} className="dropzone__icon dropzone__icon--success" />
            <p className="dropzone__title">Upload successful!</p>
            {uploadResult && (
              <div className="upload-result" id="upload-result">
                <div className="upload-result__row">
                  <FileText size={16} />
                  <span>{uploadResult.original_filename}</span>
                </div>
                <div className="upload-result__row upload-result__row--muted">
                  <span>ID:</span>
                  <code id="upload-document-id">{uploadResult.document_id}</code>
                </div>
                <div className="upload-result__row upload-result__row--muted">
                  <span>Type:</span>
                  <span>{uploadResult.file_type}</span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ── ERROR ── */}
        {status === STATUS.ERROR && (
          <div className="dropzone__inner" onClick={(e) => e.stopPropagation()}>
            <XCircle size={48} className="dropzone__icon dropzone__icon--error" />
            <p className="dropzone__title">Upload failed</p>
            <p className="dropzone__error-message" id="upload-error-msg">
              {validationError || uploadError}
            </p>
          </div>
        )}
      </div>

      {/* ── Extraction Preview ── */}
      {extractionResult && (
        <div className="extraction-preview" id="extraction-preview">
          <div className="extraction-header">
            <h3>Extracted Text</h3>
            <span className="badge">
              {extractionResult.total_pages} page{extractionResult.total_pages !== 1 && "s"} · {extractionResult.total_chars.toLocaleString()} chars
            </span>
          </div>

          {extractionResult.ocr_required && (
            <div className="alert alert--warning">
              <AlertTriangle size={18} />
              <span>
                <strong>Warning:</strong> This document contains pages with little or no extractable text. It may be scanned or image-only.
              </span>
            </div>
          )}

          <div className="extraction-scroll-area">
            {extractionResult.pages.map((page) => (
              <div key={page.page_number} className="extraction-page">
                <div className="extraction-page-header">
                  Page {page.page_number}
                </div>
                <div className="extraction-page-content">
                  {page.has_text ? (
                    <pre>{page.text}</pre>
                  ) : (
                    <em className="text-muted">No text extracted from this page.</em>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Action buttons ── */}
      <div className="dropzone-actions">
        {(status === STATUS.SUCCESS || status === STATUS.ERROR) && (
          <button className="btn btn--outline" onClick={reset} id="upload-reset-btn" disabled={isExtracting}>
            Upload another document
          </button>
        )}
        
        {status === STATUS.SUCCESS && uploadResult && !extractionResult && (
          <button 
            className="btn btn--primary" 
            onClick={handleExtract} 
            disabled={isExtracting}
            id="extract-text-btn"
          >
            {isExtracting ? (
              <><Loader size={16} className="icon-spin" /> Extracting...</>
            ) : (
              <><Type size={16} /> Extract Text</>
            )}
          </button>
        )}
      </div>
      
      {extractionError && (
        <p className="extraction-error" id="extraction-error-msg">
          <AlertTriangle size={16} /> {extractionError}
        </p>
      )}
    </div>
  );
}
