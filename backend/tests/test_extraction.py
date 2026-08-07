"""
Tests for Phase 2: Page-Aware PDF Text Extraction
"""

import json
import uuid
from pathlib import Path

import fitz
import pytest
from fastapi.testclient import TestClient

from app.config import EXTRACTIONS_DIR, UPLOAD_DIR
from app.main import app
from app.repositories import extraction_store
from app.services.pdf_extractor import extract_text

client = TestClient(app)


@pytest.fixture
def sample_pdf_path(tmp_path: Path) -> Path:
    """Create a real (minimal) PDF with 2 pages for testing."""
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    
    # Page 1
    page1 = doc.new_page()
    page1.insert_text(fitz.Point(50, 50), "This is page 1 of the rental agreement.\n\nIt has some text.")
    
    # Page 2
    page2 = doc.new_page()
    page2.insert_text(fitz.Point(50, 50), "This is page 2 of the sample rental agreement.\n\nIt outlines the terms and conditions of the contract in great detail.")

    
    doc.save(pdf_path)
    doc.close()
    return pdf_path


@pytest.fixture
def empty_pdf_path(tmp_path: Path) -> Path:
    """Create a PDF with no text (only an image/shape)."""
    pdf_path = tmp_path / "empty.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(50, 50, 100, 100), color=(1, 0, 0), fill=(1, 0, 0))
    doc.save(pdf_path)
    doc.close()
    return pdf_path


@pytest.fixture
def uploaded_pdf(sample_pdf_path: Path) -> str:
    """Simulate an uploaded PDF and return its document_id."""
    doc_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{doc_id}.pdf"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(sample_pdf_path.read_bytes())
    return doc_id


@pytest.fixture
def uploaded_empty_pdf(empty_pdf_path: Path) -> str:
    """Simulate an uploaded empty PDF and return its document_id."""
    doc_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{doc_id}.pdf"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(empty_pdf_path.read_bytes())
    return doc_id


def test_normal_pdf_extraction(uploaded_pdf: str):
    """Test extracting a normal multi-page PDF."""
    pdf_path = UPLOAD_DIR / f"{uploaded_pdf}.pdf"
    result = extract_text(pdf_path, uploaded_pdf, "sample.pdf")
    
    assert result.extraction_status == "success"
    assert result.ocr_required is False
    assert result.total_pages == 2
    assert len(result.pages) == 2
    assert len(result.chunks) > 0
    
    # Check page content
    assert "page 1" in result.pages[0].text
    assert "page 2" in result.pages[1].text
    
    # Check stable chunk IDs and page mapping
    chunk = result.chunks[0]
    assert chunk.document_id == uploaded_pdf
    assert chunk.page_number == 1
    assert chunk.chunk_id.startswith(uploaded_pdf[:8])
    assert chunk.chunk_id.endswith("_p1_c0")


def test_empty_pdf_extraction(uploaded_empty_pdf: str):
    """Test extracting a PDF with no text (e.g. scanned image)."""
    pdf_path = UPLOAD_DIR / f"{uploaded_empty_pdf}.pdf"
    result = extract_text(pdf_path, uploaded_empty_pdf, "empty.pdf")
    
    assert result.extraction_status == "no_text"
    assert result.ocr_required is True
    assert result.total_pages == 1
    assert len(result.pages) == 1
    assert result.pages[0].has_text is False
    assert len(result.chunks) == 0


def test_api_extract_endpoint(uploaded_pdf: str):
    """Test POST /api/documents/{id}/extract."""
    response = client.post(f"/api/documents/{uploaded_pdf}/extract")
    assert response.status_code == 200
    data = response.json()
    
    assert data["document_id"] == uploaded_pdf
    assert data["extraction_status"] == "success"
    assert data["total_pages"] == 2
    assert len(data["pages"]) == 2
    assert len(data["chunks"]) > 0
    assert "page 1" in data["full_text"]


def test_api_extraction_is_idempotent(uploaded_pdf: str):
    """Test extracting twice returns the same result and doesn't duplicate chunks."""
    # First extraction
    res1 = client.post(f"/api/documents/{uploaded_pdf}/extract")
    assert res1.status_code == 200
    
    # Second extraction
    res2 = client.post(f"/api/documents/{uploaded_pdf}/extract")
    assert res2.status_code == 200
    
    # Should be identical
    assert res1.json() == res2.json()


def test_api_get_extraction(uploaded_pdf: str):
    """Test GET /api/documents/{id}/extraction."""
    # 1. Not extracted yet -> 404
    res = client.get(f"/api/documents/{uploaded_pdf}/extraction")
    assert res.status_code == 404
    
    # 2. Extract
    client.post(f"/api/documents/{uploaded_pdf}/extract")
    
    # 3. Now should be available
    res = client.get(f"/api/documents/{uploaded_pdf}/extraction")
    assert res.status_code == 200
    assert res.json()["document_id"] == uploaded_pdf


def test_api_404_if_not_uploaded():
    """Test extracting an unknown document."""
    fake_id = str(uuid.uuid4())
    res = client.post(f"/api/documents/{fake_id}/extract")
    assert res.status_code == 404


def test_chunk_ids_are_stable(uploaded_pdf: str):
    """Test that chunk IDs are deterministic."""
    pdf_path = UPLOAD_DIR / f"{uploaded_pdf}.pdf"
    
    # Extract once
    res1 = extract_text(pdf_path, uploaded_pdf, "sample.pdf")
    ids1 = [c.chunk_id for c in res1.chunks]
    
    # Extract again
    res2 = extract_text(pdf_path, uploaded_pdf, "sample.pdf")
    ids2 = [c.chunk_id for c in res2.chunks]
    
    assert ids1 == ids2
