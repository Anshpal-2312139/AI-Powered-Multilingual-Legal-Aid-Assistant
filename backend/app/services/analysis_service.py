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
    RiskAnalysisOutput,
    RiskFlag,
)
from app.repositories import extraction_store
from app.services.llm_service import generate_structured
from app.services.retrieval.corrective import retrieve_with_correction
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
    
    # 3. Iterative Retrieval Correction RAG Pass
    logger.info("Running iterative retrieval correction for relevant laws...")
    queries = _generate_rag_queries(initial_analysis)
    
    retriever = get_retriever()
    all_retrieved_chunks = []
    total_retrieval_attempts = 0
    total_filtered_out = 0
    
    for q in queries:
        try:
            report = retrieve_with_correction(q, retriever=retriever, top_k=3)
            total_retrieval_attempts += report.attempts
            total_filtered_out += report.filtered_out_count
            all_retrieved_chunks.extend(report.results)
        except Exception as e:
            logger.warning("Corrective RAG search failed for query '%s': %s", q, e)
            
    # Deduplicate chunks based on chunk_id, keeping the highest score
    best_chunks = {}
    for c in all_retrieved_chunks:
        prev = best_chunks.get(c.chunk_id)
        if prev is None or c.score > prev.score:
            best_chunks[c.chunk_id] = c
    unique_chunks = sorted(best_chunks.values(), key=lambda c: c.score, reverse=True)[:5]
    
    relevant_laws: List[RelevantLawExplanation] = []
    insufficient_evidence = False
    
    # 4. Secondary LLM Pass: Ground laws in retrieved text
    if not unique_chunks:
        logger.warning("No verified legal chunks remained after retrieval correction. Flagging insufficient evidence.")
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

    # 5. Explainable Legal Risk Analysis Pass
    logger.info("Running explainable clause-level legal risk analysis...")
    risk_flags: List[RiskFlag] = []
    overall_risk_level = "none"
    risk_prompt = (
        f"Review the following legal document and identify potentially risky, one-sided, "
        f"ambiguous, penalty-heavy, missing-detail, or unenforceable clauses.\n\n"
        f"DOCUMENT TEXT:\n"
        f"-----------------\n"
        f"{safe_text}\n"
        f"-----------------\n\n"
        f"RULES:\n"
        f"- Only flag risks that are directly evidenced by the text (use exact quotes in evidence_quote).\n"
        f"- Assign severity as 'high', 'medium', or 'low' carefully.\n"
        f"- Explain clearly in plain English why a reader should pay attention.\n"
        f"- Do NOT confuse paragraph numbers with page numbers; set page_number to null if unsure.\n"
        f"- If the document is a sample/specimen or has few risks, note that honestly with appropriate severity."
    )
    try:
        risk_output = generate_structured(
            prompt=risk_prompt,
            response_model=RiskAnalysisOutput,
            system_prompt="You are an experienced Indian legal reviewer producing explainable clause-level risk flags strictly grounded in exact document quotes."
        )
        severity_order = {"high": 3, "medium": 2, "low": 1}
        risk_flags = [
            flag for flag in risk_output.risk_flags
            if (flag.clause_title or "").strip() and (flag.explanation or "").strip()
        ]
        risk_flags.sort(key=lambda f: severity_order.get(f.severity, 0), reverse=True)
        if any(f.severity == "high" for f in risk_flags):
            overall_risk_level = "high"
        elif any(f.severity == "medium" for f in risk_flags):
            overall_risk_level = "medium"
        elif risk_flags:
            overall_risk_level = "low"
    except Exception as e:
        logger.warning("Explainable risk analysis pass failed (continuing without risk flags): %s", e)

    # 6. Assemble final response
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
        insufficient_evidence=insufficient_evidence,
        risk_analysis=risk_flags,
        overall_risk_level=overall_risk_level,
        retrieval_attempts=total_retrieval_attempts,
        filtered_out_chunks=total_filtered_out,
    )
