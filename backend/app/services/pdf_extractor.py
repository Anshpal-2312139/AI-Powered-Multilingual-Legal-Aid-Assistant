"""
app/services/pdf_extractor.py — Phase 2
─────────────────────────────────────────
Page-aware PDF text extraction using PyMuPDF (fitz).

Design rules
────────────
• NEVER executes uploaded content — read-only text extraction only.
• PyMuPDF opens the file in read mode and extracts text via its own parser.
• All source location data (page_number, start_char) is preserved for
  the future "Show Me Where" feature.
• Stable chunk IDs: {doc_id_8chars}_p{page}_c{chunk_index}
• Scanned/image PDFs are detected and flagged — no OCR attempted.

Extraction status values
────────────────────────
  "success"  — text extracted from every page
  "partial"  — some pages have text, others are blank/scanned
  "no_text"  — no extractable text on any page (OCR required)
  "error"    — PyMuPDF could not open or parse the file
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF

from app.config import (
    EXTRACTION_CHUNK_SIZE,
    MIN_TEXT_CHARS_PER_PAGE,
)
from app.services.ocr_service import extract_page_ocr

logger = logging.getLogger(__name__)

# ── Data models ───────────────────────────────────────────────────────────────

@dataclass
class PageContent:
    """Text content of a single PDF page."""
    page_number: int        # 1-based
    text:        str        # cleaned text
    char_count:  int        # len(text)
    has_text:    bool       # True if char_count >= MIN_TEXT_CHARS_PER_PAGE


@dataclass
class DocumentChunk:
    """
    A sub-page chunk of text with stable source location.

    chunk_id format: {doc_id[:8]}_p{page_number}_c{chunk_index}
    This ID is stable: same document + same content → same ID every time.
    """
    chunk_id:    str
    document_id: str
    page_number: int        # 1-based — NEVER discard this
    chunk_index: int        # 0-based index within the page
    text:        str
    char_count:  int
    start_char:  int        # character offset from start of page text


@dataclass
class ExtractionResult:
    """Complete extraction result for one document."""
    document_id:       str
    original_filename: str
    total_pages:       int
    total_chars:       int
    extraction_status: str                  # success | partial | no_text | error
    ocr_required:      bool
    ocr_used:          bool
    warnings:          List[str]
    extracted_at:      str                  # ISO 8601 UTC timestamp
    pages:             List[PageContent]
    chunks:            List[DocumentChunk]
    error_detail:      Optional[str] = None # set when status == "error"

    @property
    def full_text(self) -> str:
        """Concatenated text of all pages, separated by form-feeds."""
        return "\f".join(p.text for p in self.pages)


# ── Text cleaning ─────────────────────────────────────────────────────────────

_CTRL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EXCESSIVE_BLANK_LINES = re.compile(r"\n{3,}")
_TRAILING_SPACES = re.compile(r"[ \t]+$", re.MULTILINE)


def _clean_text(raw: str) -> str:
    """
    Legal-safe text cleaning:
    1. Normalise Unicode to NFC (combines diacritics)
    2. Normalise line endings  (\r\n, \r  →  \n)
    3. Strip null bytes and non-printable control chars
    4. Strip trailing whitespace per line
    5. Collapse 3+ consecutive blank lines → 2
    Does NOT: merge paragraphs, strip indentation, remove hyphens.
    """
    text = unicodedata.normalize("NFC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CTRL_CHARS.sub("", text)
    text = _TRAILING_SPACES.sub("", text)
    text = _EXCESSIVE_BLANK_LINES.sub("\n\n", text)
    return text.strip()


# ── Chunking ──────────────────────────────────────────────────────────────────

def _chunk_page_text(
    text: str,
    document_id: str,
    page_number: int,
    chunk_size: int = EXTRACTION_CHUNK_SIZE,
) -> List[DocumentChunk]:
    """
    Split a page's text into chunks of at most chunk_size chars.

    Splits on double-newline paragraph boundaries first, then on
    sentence boundaries if a paragraph is still too long — preserving
    legal structure as much as possible.
    """
    if not text:
        return []

    doc_prefix = document_id[:8]
    paragraphs = re.split(r"\n\n+", text)

    raw_chunks: List[str] = []
    current     = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(current) + len(para) + 2 <= chunk_size:
            current = (current + "\n\n" + para).strip() if current else para
        else:
            if current:
                raw_chunks.append(current)
            # If the paragraph itself exceeds chunk_size, split it further
            if len(para) > chunk_size:
                # Split on sentence boundary (. ? !) keeping the delimiter
                sentences = re.split(r"(?<=[.?!])\s+", para)
                buf = ""
                for sent in sentences:
                    if len(buf) + len(sent) + 1 <= chunk_size:
                        buf = (buf + " " + sent).strip() if buf else sent
                    else:
                        if buf:
                            raw_chunks.append(buf)
                        # Last resort: hard split
                        while len(sent) > chunk_size:
                            raw_chunks.append(sent[:chunk_size])
                            sent = sent[chunk_size:]
                        buf = sent
                if buf:
                    raw_chunks.append(buf)
                current = ""
            else:
                current = para

    if current:
        raw_chunks.append(current)

    # Build DocumentChunk objects with stable IDs and source offsets
    chunks: List[DocumentChunk] = []
    cursor = 0
    for idx, chunk_text in enumerate(raw_chunks):
        # Advance cursor to where this chunk actually starts in the page text
        pos = text.find(chunk_text, cursor)
        start = pos if pos != -1 else cursor

        chunks.append(
            DocumentChunk(
                chunk_id    = f"{doc_prefix}_p{page_number}_c{idx}",
                document_id = document_id,
                page_number = page_number,
                chunk_index = idx,
                text        = chunk_text,
                char_count  = len(chunk_text),
                start_char  = start,
            )
        )
        cursor = start + len(chunk_text)

    return chunks


# ── Main extractor ────────────────────────────────────────────────────────────

def extract_text(
    pdf_path: Path,
    document_id: str,
    original_filename: str,
    chunk_size: int = EXTRACTION_CHUNK_SIZE,
    min_chars: int = MIN_TEXT_CHARS_PER_PAGE,
) -> ExtractionResult:
    """
    Extract text from a PDF file page by page.

    Parameters
    ----------
    pdf_path          : absolute path to the stored PDF (data/uploads/<uuid>.pdf)
    document_id       : UUID assigned at upload time
    original_filename : the user's original filename (for display only)
    chunk_size        : max chars per chunk
    min_chars         : pages below this are considered "no text"

    Returns
    -------
    ExtractionResult with all pages, chunks, status, and warnings.
    Never raises — errors are captured in ExtractionResult.error_detail.
    """
    timestamp = datetime.now(timezone.utc).isoformat()
    warnings:  List[str] = []
    pages:     List[PageContent] = []
    chunks:    List[DocumentChunk] = []

    # ── Open PDF ─────────────────────────────────────────────────────────────
    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        logger.error("PyMuPDF failed to open %s: %s", pdf_path, exc)
        return ExtractionResult(
            document_id       = document_id,
            original_filename = original_filename,
            total_pages       = 0,
            total_chars       = 0,
            extraction_status = "error",
            ocr_required      = False,
            ocr_used          = False,
            warnings          = [],
            extracted_at      = timestamp,
            pages             = [],
            chunks            = [],
            error_detail      = str(exc),
        )

    total_pages = len(doc)
    pages_with_text = 0
    ocr_used_any = False

    # ── Extract page by page ─────────────────────────────────────────────────
    for page_index in range(total_pages):
        page_number = page_index + 1        # 1-based for humans
        try:
            page = doc[page_index]
            raw_text = page.get_text("text")  # plain text extraction
        except Exception as exc:
            warning = f"Page {page_number}: extraction error — {exc}"
            warnings.append(warning)
            logger.warning(warning)
            raw_text = ""

        cleaned = _clean_text(raw_text)
        has_text = len(cleaned) >= min_chars

        if not has_text:
            logger.info("Page %d: Insufficient text. Attempting OCR fallback.", page_number)
            ocr_text = extract_page_ocr(page)
            ocr_cleaned = _clean_text(ocr_text)
            
            if len(ocr_cleaned) >= min_chars:
                cleaned = ocr_cleaned
                has_text = True
                ocr_used_any = True
                pages_with_text += 1
                msg = f"Page {page_number}: Used OCR fallback (accuracy may vary depending on document quality)."
                warnings.append(msg)
                logger.info(msg)
            else:
                msg = (
                    f"Page {page_number}: little/no extractable text "
                    f"({len(cleaned)} chars) even after OCR attempt."
                )
                warnings.append(msg)
        else:
            pages_with_text += 1

        page_obj = PageContent(
            page_number = page_number,
            text        = cleaned,
            char_count  = len(cleaned),
            has_text    = has_text,
        )
        pages.append(page_obj)

        # Chunk this page's text
        page_chunks = _chunk_page_text(
            text        = cleaned,
            document_id = document_id,
            page_number = page_number,
            chunk_size  = chunk_size,
        )
        chunks.extend(page_chunks)

    doc.close()

    # ── Determine overall status ─────────────────────────────────────────────
    if total_pages == 0:
        status = "no_text"
        ocr_required = True
    elif pages_with_text == 0:
        status = "no_text"
        ocr_required = True
    elif pages_with_text < total_pages:
        status = "partial"
        ocr_required = True
    else:
        status = "success"
        ocr_required = False

    total_chars = sum(p.char_count for p in pages)

    logger.info(
        "Extracted %s: %d pages, %d chars, %d chunks, status=%s, ocr_used=%s",
        document_id[:8], total_pages, total_chars, len(chunks), status, ocr_used_any
    )

    return ExtractionResult(
        document_id       = document_id,
        original_filename = original_filename,
        total_pages       = total_pages,
        total_chars       = total_chars,
        extraction_status = status,
        ocr_required      = ocr_required,
        ocr_used          = ocr_used_any,
        warnings          = warnings,
        extracted_at      = timestamp,
        pages             = pages,
        chunks            = chunks,
    )
