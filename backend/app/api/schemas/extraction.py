"""
app/api/schemas/extraction.py — Phase 2
─────────────────────────────────────────
Pydantic response schemas for the extraction API.

These schemas are deliberately separate from the internal dataclasses
in pdf_extractor.py so the API contract can evolve independently.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel


class PageTextSchema(BaseModel):
    """Text content of a single PDF page."""
    page_number: int
    text:        str
    char_count:  int
    has_text:    bool


class DocumentChunkSchema(BaseModel):
    """
    A text chunk with its source location.

    page_number and start_char are preserved for the future
    'Show Me Where' feature — never set to None.
    """
    chunk_id:    str
    document_id: str
    page_number: int    # 1-based page in the original PDF
    chunk_index: int    # 0-based index within the page
    text:        str
    char_count:  int
    start_char:  int    # char offset from start of page text


class ExtractionResponse(BaseModel):
    """
    Full extraction response returned by POST /extract and GET /extraction.

    extraction_status values:
      "success"  — text extracted from all pages
      "partial"  — some pages have text, some are blank or scanned
      "no_text"  — no extractable text — OCR required
      "error"    — PyMuPDF could not open the file
    """
    document_id:       str
    original_filename: str
    total_pages:       int
    total_chars:       int
    full_text:         str
    extraction_status: str
    ocr_required:      bool
    ocr_used:          bool = False
    warnings:          List[str]
    extracted_at:      str
    pages:             List[PageTextSchema]
    chunks:            List[DocumentChunkSchema]
    error_detail:      Optional[str] = None


class ExtractionStatusResponse(BaseModel):
    """Lightweight status-only response (used for polling)."""
    document_id:       str
    extraction_status: str
    ocr_required:      bool
    total_pages:       int
    total_chars:       int
    extracted_at:      Optional[str] = None
