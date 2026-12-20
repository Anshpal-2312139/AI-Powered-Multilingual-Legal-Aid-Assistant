import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.services.pdf_extractor import ExtractionResult, PageContent, DocumentChunk
from app.repositories import extraction_store

client = TestClient(app)

def mock_call_ollama_success(prompt: str, system: str = "", require_json: bool = True, json_schema=None) -> str:
    """Mock the Ollama API returning valid JSON."""
    if "InitialAnalysisOutput" in prompt:
        return json.dumps({
            "document_type": "Rental Agreement",
            "classification_confidence": 0.95,
            "short_summary": "A standard rental agreement for an apartment.",
            "detailed_explanation": "This is a detailed explanation.",
            "parties": [{"fact": "John Doe (Landlord)", "quote": "LANDLORD: John Doe", "page_number": 1}],
            "important_dates": [{"fact": "Starts Sept 1", "quote": "commencing on September 1, 2026", "page_number": 1}],
            "amounts": [{"fact": "$1500 rent", "quote": "monthly rent shall be $1,500", "page_number": 1}],
            "allegations_or_issues": [],
            "obligations": [{"fact": "Pay rent", "quote": "payable on the 1st", "page_number": 1}],
            "required_actions": [],
            "attention_points": ["Notice period is 30 days."],
            "difficult_terms": [{"term": "Term", "simple_explanation": "Duration of lease"}]
        })
    elif "LawListOutput" in prompt:
        return json.dumps({
            "laws": [
                {
                    "legal_principle": "Tenant's obligation to pay rent.",
                    "explanation": "Based on the chunks, a tenant must pay rent on time.",
                    "source_chunk_ids": ["test_chunk_1"],
                    "source_names": ["Transfer of Property Act"]
                }
            ]
        })
    elif "RiskAnalysisOutput" in prompt:
        return json.dumps({
            "risk_flags": [
                {
                    "clause_title": "Monthly Rent Obligation",
                    "severity": "low",
                    "category": "Payment",
                    "explanation": "Tenant must pay rent on the 1st of every month.",
                    "evidence_quote": "monthly rent shall be $1,500",
                    "page_number": 1,
                    "recommended_action": "Confirm grace period for late payment."
                }
            ]
        })
    return "{}"


@patch("app.services.analysis_service.get_retriever")
@patch("app.services.llm_service._call_ollama", side_effect=mock_call_ollama_success)
def test_document_analysis_pipeline(mock_ollama, mock_get_retriever):
    # 1. Setup mock extraction
    doc_id = "test_doc_123"
    extraction = ExtractionResult(
        document_id=doc_id,
        total_pages=1,
        total_chars=100,
        extraction_status="success",
        ocr_required=False,
        ocr_used=False,
        original_filename="test.pdf",
        warnings=[],
        extracted_at="2026-08-07T00:00:00Z",
        pages=[PageContent(page_number=1, text="fake rental text", char_count=100, has_text=True)],
        chunks=[DocumentChunk(chunk_id="c1", document_id=doc_id, page_number=1, chunk_index=0, start_char=0, text="fake rental text", char_count=100)]
    )
    extraction_store.save(extraction)

    # 2. Setup mock RAG
    mock_retriever = MagicMock()
    mock_retriever.is_available.return_value = True
    
    class MockResult:
        def __init__(self, chunk_id, text, source_id):
            self.chunk_id = chunk_id
            self.text = text
            self.source_id = source_id
            self.section = "Section 108"
            self.chapter = "Leases"
            self.authority = "Parliament of India"
            self.jurisdiction = "India"
            self.version = "v1"
            self.doc_type = "statute"
            self.score = 0.85
            self.retriever = "mock"
            self.rank = 1
            
    mock_retriever.search.return_value = [
        MockResult("test_chunk_1", "The tenant must pay rent.", "Transfer of Property Act")
    ]
    mock_get_retriever.return_value = mock_retriever

    # 3. Call API
    response = client.post(f"/api/documents/{doc_id}/analyze")
    assert response.status_code == 200
    
    data = response.json()
    assert data["document_id"] == doc_id
    assert data["document_type"] == "Rental Agreement"
    assert len(data["parties"]) == 1
    assert data["parties"][0]["fact"] == "John Doe (Landlord)"
    
    assert len(data["relevant_laws"]) == 1
    assert data["relevant_laws"][0]["legal_principle"] == "Tenant's obligation to pay rent."
    assert "test_chunk_1" in data["relevant_laws"][0]["source_chunk_ids"]
    assert data["insufficient_evidence"] is False
    assert data["overall_risk_level"] == "low"
    assert len(data["risk_analysis"]) == 1
    assert data["retrieval_attempts"] >= 1
