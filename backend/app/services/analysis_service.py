"""
app/services/analysis_service.py — Phase 5
─────────────────────────────────────────────
Orchestrates the document analysis pipeline:
1. Analyzes the document text to extract facts and issues.
2. Retrieves relevant legal chunks via RAG based on those issues.
3. Analyzes the retrieved laws to explain how they apply to the document.
"""

import logging
from datetime import datetime, timezone
from typing import List

from app.api.schemas.analysis import (
    DocumentAnalysisResponse,
    InitialAnalysisOutput,
    RelevantLawExplanation,
)
from app.repositories import extraction_store
from app.services.llm_service import generate_structured
from app.services.retrieval.factory import get_retriever

logger = logging.getLogger(__name__)


class AnalysisError(Exception):
    pass


def _truncate_text(text: str, max_chars: int = 15000) -> str:
    """Safeguard: truncate extremely long documents so we don't blow up context window."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n...[TEXT TRUNCATED FOR ANALYSIS]..."


def _generate_rag_queries(analysis: InitialAnalysisOutput) -> List[str]:
    """Generate search queries based on the extracted issues and document type."""
    queries = []
    
    # 1. Base query on the document type
    queries.append(f"Laws related to {analysis.document_type}")
    
    # 2. Add queries for specific allegations/issues
    for issue in analysis.allegations_or_issues:
        queries.append(f"Legal provisions for: {issue.fact}")
        
    # 3. Add queries for obligations if no issues found
    if not queries and analysis.obligations:
        for ob in analysis.obligations[:2]:
            queries.append(f"Legal requirements for: {ob.fact}")
            
    return queries


def analyze_document(document_id: str) -> DocumentAnalysisResponse:
    """
    Run the full Phase 5 analysis pipeline.
    """
    logger.info("Starting analysis for document: %s", document_id)
    
    # 1. Load Extracted Text (Phase 2 output)
    extraction = extraction_store.load(document_id)
    if extraction is None:
        raise AnalysisError("Document text has not been extracted yet. Call /extract first.")
    
    if extraction.extraction_status == "error" or extraction.total_chars == 0:
        raise AnalysisError("Cannot analyze document: no readable text found (may be an image).")
    
    safe_text = _truncate_text(extraction.full_text)
    
    # 2. Initial LLM Pass: Extract structure and facts
    logger.info("Running initial structure extraction...")
    base_prompt = (
        f"Analyze the following legal document and extract the requested facts, parties, "
        f"dates, and obligations.\n\n"
        f"DOCUMENT TEXT:\n"
        f"-----------------\n"
        f"{safe_text}\n"
        f"-----------------\n\n"
        f"CRITICAL RULE: Do NOT fabricate or guess information. Only extract what is explicitly written."
    )
    
    initial_analysis = generate_structured(
        prompt=base_prompt,
        response_model=InitialAnalysisOutput,
        system_prompt="You are an expert legal paralegal. Extract facts precisely without adding external knowledge."
    )
    
    # 3. RAG Retrieval Pass
    logger.info("Running RAG retrieval for relevant laws...")
    queries = _generate_rag_queries(initial_analysis)
    
    retriever = get_retriever()
    all_retrieved_chunks = []
    
    # Retrieve top 3 chunks for each query
    for q in queries:
        try:
            results = retriever.search(q, top_k=3)
            all_retrieved_chunks.extend(results)
        except Exception as e:
            logger.warning("RAG search failed for query '%s': %s", q, e)
            
    # Deduplicate chunks based on chunk_id
    seen_ids = set()
    unique_chunks = []
    for c in all_retrieved_chunks:
        if c.chunk_id not in seen_ids:
            seen_ids.add(c.chunk_id)
            unique_chunks.append(c)
            
    # Keep only the top 5 overall to not overload LLM
    unique_chunks = unique_chunks[:5]
    
    relevant_laws: List[RelevantLawExplanation] = []
    insufficient_evidence = False
    
    # 4. Secondary LLM Pass: Ground laws in retrieved text
    if not unique_chunks:
        logger.warning("No relevant legal chunks retrieved. Flagging insufficient evidence.")
        insufficient_evidence = True
    else:
        logger.info("Generating grounded legal explanations...")
        
        # Build context from chunks
        context_text = ""
        for i, chunk in enumerate(unique_chunks):
            context_text += f"\n--- SOURCE CHUNK [{i}] (ID: {chunk.chunk_id}, Source: {chunk.source_id}) ---\n"
            context_text += f"{chunk.text}\n"
            
        law_prompt = (
            f"You are a legal advisor. I will provide you with a summary of a client's situation "
            f"and a set of exact legal texts (SOURCE CHUNKS).\n\n"
            f"SITUATION SUMMARY:\n{initial_analysis.short_summary}\n\n"
            f"KEY ISSUES/OBLIGATIONS:\n"
            f"{[i.fact for i in initial_analysis.allegations_or_issues + initial_analysis.obligations]}\n\n"
            f"RETRIEVED LEGAL SOURCE CHUNKS:\n"
            f"{context_text}\n\n"
            f"TASK:\n"
            f"Explain how these specific laws apply to the situation. "
            f"CRITICAL RULE: You MUST ONLY base your explanation on the provided SOURCE CHUNKS. "
            f"Do not invent laws or use outside knowledge. Cite the Chunk IDs and Source Titles you use."
        )
        
        # We need a dynamic container for the LLM to return a list of laws
        from pydantic import BaseModel, Field
        class LawListOutput(BaseModel):
            laws: List[RelevantLawExplanation] = Field(description="List of relevant law explanations.")
            
        try:
            law_output = generate_structured(
                prompt=law_prompt,
                response_model=LawListOutput,
                system_prompt="You are a strict legal analyst. Only explain laws provided in the context."
            )
            relevant_laws = law_output.laws
        except Exception as e:
            logger.error("Failed to generate grounded law explanations: %s", e)
            insufficient_evidence = True

    # 5. Assemble final response
    now_iso = datetime.now(timezone.utc).isoformat()
    return DocumentAnalysisResponse(
        document_id=document_id,
        analyzed_at=now_iso,
        document_type=initial_analysis.document_type,
        classification_confidence=initial_analysis.classification_confidence,
        short_summary=initial_analysis.short_summary,
        detailed_explanation=initial_analysis.detailed_explanation,
        parties=initial_analysis.parties,
        important_dates=initial_analysis.important_dates,
        amounts=initial_analysis.amounts,
        allegations_or_issues=initial_analysis.allegations_or_issues,
        obligations=initial_analysis.obligations,
        required_actions=initial_analysis.required_actions,
        attention_points=initial_analysis.attention_points,
        difficult_terms=initial_analysis.difficult_terms,
        relevant_laws=relevant_laws,
        insufficient_evidence=insufficient_evidence
    )
