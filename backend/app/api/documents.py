"""
Documents API Router — Phase 1 + Phase 2

Phase 1 endpoints
─────────────────
  POST /api/documents                          Upload a PDF

Phase 2 endpoints
─────────────────
  POST /api/documents/{document_id}/extract    Extract text (idempotent)
  GET  /api/documents/{document_id}/extraction Retrieve saved extraction
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.api.schemas.document import UploadResponse
from app.api.schemas.extraction import ExtractionResponse, ExtractionStatusResponse
from app.config import UPLOAD_DIR
from app.repositories import extraction_store
from app.services.document_service import process_upload
from app.services.pdf_extractor import extract_text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])


# ── Phase 1 ───────────────────────────────────────────────────────────────────

@router.post("", response_model=UploadResponse, status_code=201)
async def upload_document(file: UploadFile = File(...)):
    """
    Accept a legal document upload (PDF only).

    - Validates file type, extension, size and magic bytes.
    - Generates a UUID document_id (original filename is never used as the key).
    - Stores the file safely in data/uploads/<uuid>.pdf.
    - Returns structured JSON: document_id, original_filename, status, file_type.
    """
    result = await process_upload(file)
    return result


# ── Phase 2 ───────────────────────────────────────────────────────────────────

@router.post(
    "/{document_id}/extract",
    response_model=ExtractionResponse,
    status_code=200,
    summary="Extract text from an uploaded PDF",
)
async def extract_document(document_id: str):
    """
    Extract text from a previously uploaded PDF, page by page.

    - Idempotent: if extraction was already done, returns the cached result.
    - Detects scanned/image-only PDFs and sets ocr_required=True.
    - Preserves page numbers and chunk source locations (for 'Show Me Where').
    - Never executes the uploaded file — read-only PyMuPDF extraction only.

    Returns ExtractionResponse with pages[], chunks[], status, and warnings.
    """
    # 1. Locate the uploaded file
    pdf_path = UPLOAD_DIR / f"{document_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Document '{document_id}' not found. Upload it first via POST /api/documents.",
        )

    # 2. Return cached result if already extracted (idempotent)
    if extraction_store.exists(document_id):
        result = extraction_store.load(document_id)
        if result is not None:
            logger.info("Returning cached extraction for %s", document_id[:8])
            return _to_response(result)

    # 3. Extract — determine original filename from store if available
    #    (we don't store it separately in Phase 1, so fall back gracefully)
    original_filename = pdf_path.name  # "<uuid>.pdf" — best we can do without a DB

    result = extract_text(
        pdf_path          = pdf_path,
        document_id       = document_id,
        original_filename = original_filename,
    )

    # 4. Persist result
    extraction_store.save(result)

    return _to_response(result)


@router.get(
    "/{document_id}/extraction",
    response_model=ExtractionResponse,
    summary="Retrieve a saved extraction result",
)
async def get_extraction(document_id: str):
    """
    Retrieve a previously saved extraction result.

    Returns 404 if:
    - The document was never uploaded, OR
    - The document was uploaded but extraction has not been triggered yet
      (call POST /{document_id}/extract first).
    """
    result = extraction_store.load(document_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No extraction found for '{document_id}'. "
                "Trigger it first via POST /api/documents/{document_id}/extract."
            ),
        )
    return _to_response(result)


@router.get(
    "/{document_id}/extraction/status",
    response_model=ExtractionStatusResponse,
    summary="Lightweight extraction status check",
)
async def get_extraction_status(document_id: str):
    """Return a lightweight status response without the full text payload."""
    result = extraction_store.load(document_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Extraction not found.")
    return ExtractionStatusResponse(
        document_id       = result.document_id,
        extraction_status = result.extraction_status,
        ocr_required      = result.ocr_required,
        total_pages       = result.total_pages,
        total_chars       = result.total_chars,
        extracted_at      = result.extracted_at,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_response(result) -> ExtractionResponse:
    """Convert internal ExtractionResult to API response schema."""
    from app.api.schemas.extraction import PageTextSchema, DocumentChunkSchema

    return ExtractionResponse(
        document_id       = result.document_id,
        original_filename = result.original_filename,
        total_pages       = result.total_pages,
        total_chars       = result.total_chars,
        full_text         = result.full_text,
        extraction_status = result.extraction_status,
        ocr_required      = result.ocr_required,
        ocr_used          = getattr(result, "ocr_used", False),
        warnings          = result.warnings,
        extracted_at      = result.extracted_at,
        error_detail      = result.error_detail,
        pages=[
            PageTextSchema(
                page_number = p.page_number,
                text        = p.text,
                char_count  = p.char_count,
                has_text    = p.has_text,
            )
            for p in result.pages
        ],
        chunks=[
            DocumentChunkSchema(
                chunk_id    = c.chunk_id,
                document_id = c.document_id,
                page_number = c.page_number,
                chunk_index = c.chunk_index,
                text        = c.text,
                char_count  = c.char_count,
                start_char  = c.start_char,
            )
            for c in result.chunks
        ],
    )
