"""
app/api/schemas/analysis.py — Phase 5
─────────────────────────────────────────
Pydantic schemas for the LLM structured document analysis.
These models enforce the schema that Ollama must return and validate it.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class FactReference(BaseModel):
    """A fact extracted from the document with an exact quote reference."""
    fact: str = Field(description="The extracted fact (e.g. party name, date, amount).")
    quote: str = Field(description="Exact quote from the document text to prove this fact.")
    page_number: Optional[int] = Field(default=None, description="The page number where the quote is found, if known.")


class LegalTerm(BaseModel):
    """A complex legal term explained simply."""
    term: str = Field(description="The difficult legal term.")
    simple_explanation: str = Field(description="A plain-English, simple explanation of the term.")


class RelevantLawExplanation(BaseModel):
    """An explanation of relevant law grounded purely in RAG retrieved chunks."""
    legal_principle: str = Field(description="The legal concept or rule.")
    explanation: str = Field(description="How this rule applies to the document.")
    source_chunk_ids: List[str] = Field(description="List of retrieved chunk IDs that this explanation is based on.", default_factory=list)
    source_names: List[str] = Field(description="Names/titles of the authoritative legal sources (e.g. 'Constitution of India').", default_factory=list)


class InitialAnalysisOutput(BaseModel):
    """
    The first-pass LLM output extracting structure directly from the raw document.
    """
    document_type: str = Field(description="The type of legal document (e.g., 'Rental Agreement', 'Notice', 'Contract').")
    classification_confidence: float = Field(description="Confidence score from 0.0 to 1.0 of the document_type.", ge=0.0, le=1.0)
    
    short_summary: str = Field(description="A 1-2 sentence quick summary of what the document is.")
    detailed_explanation: str = Field(description="A highly detailed and comprehensive explanation of the document's contents, covering all major clauses, conditions, context, and legal implications in simple language (write at least 3-4 paragraphs to be as thorough as possible).")
    
    parties: List[FactReference] = Field(description="People or organizations involved.")
    important_dates: List[FactReference] = Field(description="Deadlines, effective dates, or historical dates.")
    amounts: List[FactReference] = Field(description="Money, fines, or quantifiable values mentioned.")
    
    allegations_or_issues: List[FactReference] = Field(description="Claims, breaches, or primary issues (if any).")
    obligations: List[FactReference] = Field(description="What the parties are required to do.")
    required_actions: List[FactReference] = Field(description="Immediate next steps or actions required from the user.")
    
    attention_points: List[str] = Field(description="Red flags, critical clauses, or things to watch out for.")
    difficult_terms: List[LegalTerm] = Field(description="Legal jargon extracted and explained simply.")


class DocumentAnalysisResponse(BaseModel):
    """
    The final combined response sent back to the frontend.
    Combines the InitialAnalysisOutput with RAG-grounded RelevantLawExplanations.
    """
    document_id: str
    analyzed_at: str
    
    # Base analysis
    document_type: str
    classification_confidence: float
    short_summary: str
    detailed_explanation: str
    
    parties: List[FactReference]
    important_dates: List[FactReference]
    amounts: List[FactReference]
    allegations_or_issues: List[FactReference]
    obligations: List[FactReference]
    required_actions: List[FactReference]
    
    attention_points: List[str]
    difficult_terms: List[LegalTerm]
    
    # RAG Grounded Law
    relevant_laws: List[RelevantLawExplanation] = Field(default_factory=list)
    insufficient_evidence: bool = Field(default=False, description="True if no relevant laws could be confidently retrieved.")
