"""
app/repositories/extraction_store.py — Phase 2
─────────────────────────────────────────────────
Persist and retrieve ExtractionResult as JSON on disk.

Storage layout
──────────────
  data/extractions/
    <document_id>.json   ← one file per document

Design
──────
• Idempotent: saving the same document_id twice overwrites the first.
• Zero database dependency — plain JSON files.
• The "Show Me Where" feature reads these files to map chunks → pages.
• Thread-safety: writes are atomic (write to temp file, then rename).
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from app.config import EXTRACTIONS_DIR
from app.services.pdf_extractor import (
    DocumentChunk,
    ExtractionResult,
    PageContent,
)

logger = logging.getLogger(__name__)


def _ensure_dir() -> None:
    EXTRACTIONS_DIR.mkdir(parents=True, exist_ok=True)


def _extraction_path(document_id: str) -> Path:
    return EXTRACTIONS_DIR / f"{document_id}.json"


# ── Serialisation ─────────────────────────────────────────────────────────────

def _to_dict(result: ExtractionResult) -> dict:
    """Convert ExtractionResult to a plain dict (JSON-serialisable)."""
    return {
        "document_id":       result.document_id,
        "original_filename": result.original_filename,
        "total_pages":       result.total_pages,
        "total_chars":       result.total_chars,
        "extraction_status": result.extraction_status,
        "ocr_required":      result.ocr_required,
        "ocr_used":          getattr(result, "ocr_used", False),
        "warnings":          result.warnings,
        "extracted_at":      result.extracted_at,
        "error_detail":      result.error_detail,
        "pages": [
            {
                "page_number": p.page_number,
                "text":        p.text,
                "char_count":  p.char_count,
                "has_text":    p.has_text,
            }
            for p in result.pages
        ],
        "chunks": [
            {
                "chunk_id":    c.chunk_id,
                "document_id": c.document_id,
                "page_number": c.page_number,
                "chunk_index": c.chunk_index,
                "text":        c.text,
                "char_count":  c.char_count,
                "start_char":  c.start_char,
            }
            for c in result.chunks
        ],
    }


def _from_dict(data: dict) -> ExtractionResult:
    """Reconstruct ExtractionResult from a plain dict."""
    pages = [
        PageContent(
            page_number = p["page_number"],
            text        = p["text"],
            char_count  = p["char_count"],
            has_text    = p["has_text"],
        )
        for p in data.get("pages", [])
    ]
    chunks = [
        DocumentChunk(
            chunk_id    = c["chunk_id"],
            document_id = c["document_id"],
            page_number = c["page_number"],
            chunk_index = c["chunk_index"],
            text        = c["text"],
            char_count  = c["char_count"],
            start_char  = c["start_char"],
        )
        for c in data.get("chunks", [])
    ]
    return ExtractionResult(
        document_id       = data["document_id"],
        original_filename = data["original_filename"],
        total_pages       = data["total_pages"],
        total_chars       = data["total_chars"],
        extraction_status = data["extraction_status"],
        ocr_required      = data["ocr_required"],
        ocr_used          = data.get("ocr_used", False),
        warnings          = data.get("warnings", []),
        extracted_at      = data["extracted_at"],
        error_detail      = data.get("error_detail"),
        pages             = pages,
        chunks            = chunks,
    )


# ── Public API ────────────────────────────────────────────────────────────────

def save(result: ExtractionResult) -> Path:
    """
    Atomically save an ExtractionResult to disk.

    Returns the path of the saved file.
    """
    _ensure_dir()
    target = _extraction_path(result.document_id)
    data   = _to_dict(result)

    # Atomic write: write to temp file in same dir, then rename
    dir_ = target.parent
    fd, tmp_path = tempfile.mkstemp(dir=str(dir_), suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, target)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    logger.info("Saved extraction: %s", target)
    return target


def load(document_id: str) -> Optional[ExtractionResult]:
    """
    Load a saved ExtractionResult by document_id.

    Returns None if the extraction has not been saved yet.
    """
    path = _extraction_path(document_id)
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return _from_dict(data)
    except Exception as exc:
        logger.error("Failed to load extraction %s: %s", document_id, exc)
        return None


def exists(document_id: str) -> bool:
    """Return True if an extraction has already been saved for this document."""
    return _extraction_path(document_id).exists()


def delete(document_id: str) -> bool:
    """Delete a saved extraction. Returns True if the file existed."""
    path = _extraction_path(document_id)
    if path.exists():
        path.unlink()
        return True
    return False
