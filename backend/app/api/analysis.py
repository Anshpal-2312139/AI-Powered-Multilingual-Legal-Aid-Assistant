"""
Analysis API Router — Phase 5
Exposes POST /api/documents/{document_id}/analyze for LLM processing.
"""

import logging
from fastapi import APIRouter, HTTPException

from app.api.schemas.analysis import DocumentAnalysisResponse
from app.services.analysis_service import analyze_document, AnalysisError
from app.services.llm_service import LLMServiceError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["analysis"])

@router.post(
    "/{document_id}/analyze",
    response_model=DocumentAnalysisResponse,
    status_code=200,
    summary="Analyze an extracted document using the local LLM and RAG engine"
)
def analyze_document_endpoint(document_id: str):
    """
    Trigger the Phase 5 analysis pipeline.
    
    - Reads the extracted text from Phase 2.
    - Calls the local Ollama LLM to extract facts, issues, and dates.
    - Queries the local ChromaDB RAG engine for relevant laws.
    - Calls the LLM again to ground explanations in the retrieved text.
    - Enforces strict JSON output via Pydantic validation loops.
    """
    try:
        result = analyze_document(document_id)
        return result
    except AnalysisError as e:
        logger.error("AnalysisError for %s: %s", document_id, e)
        raise HTTPException(status_code=400, detail=str(e))
    except LLMServiceError as e:
        logger.error("LLMServiceError for %s: %s", document_id, e)
        raise HTTPException(status_code=503, detail=f"AI service unavailable: {e}")
    except Exception as e:
        logger.exception("Unexpected error analyzing document %s: %s", document_id, e)
        raise HTTPException(status_code=500, detail="An internal error occurred during analysis.")
