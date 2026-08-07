"""
Phase 1 Tests — Document Upload API
Tests cover: valid upload, wrong extension, empty file, oversized file,
             fake PDF (wrong magic bytes), and response schema.
"""

import io
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.document_service import UPLOAD_DIR

client = TestClient(app)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Minimal valid PDF in bytes (has the %PDF magic header)
MINIMAL_PDF = b"%PDF-1.4 1 0 obj<</Type/Catalog>>endobj\nxref\n0 0\ntrailer<</Size 1>>\nstartxref\n9\n%%EOF"


def make_upload(content: bytes, filename: str, content_type: str = "application/pdf"):
    """Build a dict suitable for multipart upload with httpx TestClient."""
    return {"file": (filename, io.BytesIO(content), content_type)}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestHealthCheck:
    def test_health_returns_200(self):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json() == {"status": "healthy"}


class TestDocumentUpload:

    def test_valid_pdf_upload(self):
        """A valid PDF should return 201 with the correct JSON structure."""
        r = client.post("/api/documents", files=make_upload(MINIMAL_PDF, "contract.pdf"))
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["status"] == "uploaded"
        assert data["original_filename"] == "contract.pdf"
        assert data["file_type"] == "application/pdf"
        assert len(data["document_id"]) == 36  # UUID length

    def test_uuid_is_unique_per_upload(self):
        """Each upload must generate a distinct UUID."""
        r1 = client.post("/api/documents", files=make_upload(MINIMAL_PDF, "a.pdf"))
        r2 = client.post("/api/documents", files=make_upload(MINIMAL_PDF, "b.pdf"))
        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["document_id"] != r2.json()["document_id"]

    def test_file_is_stored_as_uuid(self):
        """Uploaded file must be stored as <uuid>.pdf — NOT the original name."""
        r = client.post("/api/documents", files=make_upload(MINIMAL_PDF, "secret.pdf"))
        assert r.status_code == 201
        doc_id = r.json()["document_id"]
        stored = UPLOAD_DIR / f"{doc_id}.pdf"
        assert stored.exists(), f"Expected stored file at {stored}"

    def test_wrong_extension_rejected(self):
        """Files with disallowed extensions (.txt, .docx, etc.) must be rejected."""
        r = client.post("/api/documents", files=make_upload(b"hello", "readme.txt", "text/plain"))
        assert r.status_code == 415

    def test_empty_file_rejected(self):
        """Zero-byte files must be rejected."""
        r = client.post("/api/documents", files=make_upload(b"", "empty.pdf"))
        assert r.status_code == 400

    def test_oversized_file_rejected(self):
        """Files larger than 10 MB must be rejected."""
        big = b"%PDF" + b"x" * (10 * 1024 * 1024 + 1)
        r = client.post("/api/documents", files=make_upload(big, "huge.pdf"))
        assert r.status_code == 413

    def test_fake_pdf_magic_bytes_rejected(self):
        """A .pdf file that doesn't start with %PDF must be rejected."""
        fake = b"This is not a PDF at all"
        r = client.post("/api/documents", files=make_upload(fake, "fake.pdf"))
        assert r.status_code == 415

    def test_path_traversal_filename_sanitized(self):
        """Filenames with path traversal attempts must be sanitised."""
        r = client.post(
            "/api/documents",
            files=make_upload(MINIMAL_PDF, "../../etc/passwd.pdf"),
        )
        assert r.status_code == 201
        assert ".." not in r.json()["original_filename"]
        assert "/" not in r.json()["original_filename"]

    def test_response_schema_complete(self):
        """Response must contain all four required fields."""
        r = client.post("/api/documents", files=make_upload(MINIMAL_PDF, "test.pdf"))
        assert r.status_code == 201
        data = r.json()
        for field in ("document_id", "original_filename", "status", "file_type"):
            assert field in data, f"Missing field: {field}"
