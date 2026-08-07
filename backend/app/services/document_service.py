"""
Document Service — Phase 1
Handles file validation, sanitization, and safe storage.
Does NOT extract text or execute uploaded content.
"""

import os
import re
import uuid
import shutil
from pathlib import Path

from fastapi import UploadFile, HTTPException

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Allowed MIME types for uploaded documents
ALLOWED_MIME_TYPES: set[str] = {
    "application/pdf",
}

# Allowed file extensions (lower-case)
ALLOWED_EXTENSIONS: set[str] = {".pdf"}

# Maximum file size: 10 MB
MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024

# Storage directory — relative to this file, two levels up → backend/data/uploads/
_BASE_DIR = Path(__file__).resolve().parent.parent.parent  # → backend/
UPLOAD_DIR: Path = _BASE_DIR / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# PDF magic bytes (first 4 bytes of every valid PDF)
PDF_MAGIC: bytes = b"%PDF"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize_filename(filename: str) -> str:
    """
    Strip directory components and replace every character that is not
    alphanumeric, a dot, a hyphen, or an underscore with an underscore.
    The result is safe to log but is NEVER used as the storage key.
    """
    # Take only the base name — prevents path traversal
    name = Path(filename).name
    # Replace unsafe characters
    name = re.sub(r"[^\w.\-]", "_", name)
    return name or "unknown"


def _detect_mime_from_bytes(header: bytes) -> str:
    """
    Inspect the first few bytes of the file to determine its real type.
    This is intentionally simple — for Phase 1 we only support PDF.
    """
    if header[:4] == PDF_MAGIC:
        return "application/pdf"
    return "application/octet-stream"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def process_upload(file: UploadFile) -> dict:
    """
    Validate, sanitize, and store an uploaded legal document.

    Returns a dict compatible with UploadResponse schema.
    Raises HTTPException on any validation failure.
    """

    # 1. Sanitize the original filename (for logging / response only)
    safe_original_name = _sanitize_filename(file.filename or "unnamed")

    # 2. Extension check
    ext = Path(safe_original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file extension '{ext}'. "
                   f"Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # 3. Read file content into memory for validation
    #    (limit read to MAX + 1 to detect oversized files efficiently)
    content: bytes = await file.read(MAX_FILE_SIZE_BYTES + 1)

    # 4. Empty file check
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    # 5. Size check
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of "
                   f"{MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    # 6. MIME / magic-bytes check
    detected_mime = _detect_mime_from_bytes(content[:8])
    if detected_mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"File content does not match an allowed type. "
                   f"Detected: '{detected_mime}'.",
        )

    # 7. Generate a UUID — this is the ONLY internal identifier
    document_id = str(uuid.uuid4())

    # 8. Store file as  <uuid>.pdf  — never uses the original filename
    dest_path: Path = UPLOAD_DIR / f"{document_id}{ext}"
    with open(dest_path, "wb") as fp:
        fp.write(content)

    return {
        "document_id": document_id,
        "original_filename": safe_original_name,
        "status": "uploaded",
        "file_type": detected_mime,
    }
