"""
app.services.retrieval.corrective
─────────────────────────────────
Iterative Retrieval Correction pipeline for RAG grounding.

Workflow:
    query -> initial retrieval -> relevance & redundancy filtering
          -> (optional single bounded corrective retry with refined query)
          -> verified context report with preserved metadata & honesty flag

Works identically over any BaseRetriever implementation (ChromaDB or NumPy).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from app.config import (
    DEFAULT_TOP_K,
    RETRIEVAL_MAX_CORRECTION_ATTEMPTS,
    RETRIEVAL_MIN_RELEVANT_CHUNKS,
    RETRIEVAL_REDUNDANCY_THRESHOLD,
    RETRIEVAL_RELEVANCE_THRESHOLD,
)
from app.services.retrieval.base import BaseRetriever, RetrievalResult
from app.services.retrieval.factory import get_retriever

logger = logging.getLogger(__name__)

_STOP_WORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "laws", "legal", "me", "my",
    "of", "on", "or", "provisions", "related", "should", "tell", "that", "the",
    "this", "to", "what", "when", "where", "which", "who", "why", "will", "with",
    "you", "your",
}

_SYNONYM_HINTS: Dict[str, str] = {
    "fraud": "cheating dishonest inducement",
    "cheat": "fraud dishonest inducement",
    "scam": "cheating fraud consumer protection",
    "deposit": "security deposit lease tenant landlord",
    "landlord": "tenant lease rent property",
    "rent": "tenant landlord lease agreement",
    "speech": "freedom expression article 19",
    "liberty": "article 21 personal life",
    "equality": "article 14 equal protection",
    "murder": "punishment imprisonment death penalty",
    "information": "rti right public authority section 3",
    "welfare": "directive principles state policy",
    "consumer": "defective goods service complaint",
}


@dataclass
class CorrectiveRetrievalReport:
    """Structured result of running retrieval verification & optional correction."""

    query: str
    refined_query: Optional[str]
    attempts: int
    initial_count: int
    filtered_out_count: int
    sufficient_evidence: bool
    results: List[RetrievalResult] = field(default_factory=list)
    backend: str = "unavailable"
    threshold: float = RETRIEVAL_RELEVANCE_THRESHOLD


def _tokenize(text: str) -> Set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 2}


def _jaccard_similarity(a: str, b: str) -> float:
    ta, tb = _tokenize(a), _tokenize(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def refine_query(query: str) -> str:
    """Strip conversational filler and append concise legal term hints for retry."""
    tokens = re.findall(r"[A-Za-z0-9\u0900-\u0DFF]+", query or "")
    keywords = [t for t in tokens if t.lower() not in _STOP_WORDS and len(t) > 1]

    # Add up to 2 targeted synonym hints when keywords are present
    extras: List[str] = []
    seen_hints = set()
    for kw in keywords:
        hint = _SYNONYM_HINTS.get(kw.lower())
        if hint and hint not in seen_hints:
            extras.append(hint)
            seen_hints.add(hint)
            if len(extras) >= 2:
                break

    base = " ".join(keywords) if keywords else (query or "").strip()
    refined = f"{base} {' '.join(extras)}".strip()
    return refined or (query or "").strip()


def _filter_and_dedupe(
    candidates: List[RetrievalResult],
    threshold: float,
    redundancy_threshold: float,
    top_k: int,
) -> tuple[List[RetrievalResult], int]:
    """Keep relevant, unique, non-redundant passages ordered by score desc."""
    best_by_id: Dict[str, RetrievalResult] = {}
    for item in candidates:
        existing = best_by_id.get(item.chunk_id)
        if existing is None or item.score > existing.score:
            best_by_id[item.chunk_id] = item

    sorted_items = sorted(best_by_id.values(), key=lambda r: r.score, reverse=True)

    kept: List[RetrievalResult] = []
    filtered_out = 0

    for item in sorted_items:
        if item.score < threshold:
            filtered_out += 1
            continue

        is_redundant = any(
            _jaccard_similarity(item.text, prev.text) >= redundancy_threshold
            for prev in kept
        )
        if is_redundant:
            filtered_out += 1
            continue

        kept.append(item)
        if len(kept) >= top_k:
            break

    # Account for any remaining items not picked after top_k? Only count relevance/redundancy drops.
    re_ranked = [
        RetrievalResult(
            chunk_id=r.chunk_id,
            text=r.text,
            source_id=r.source_id,
            section=r.section,
            chapter=r.chapter,
            authority=r.authority,
            jurisdiction=r.jurisdiction,
            version=r.version,
            doc_type=r.doc_type,
            score=r.score,
            retriever=r.retriever,
            rank=i,
        )
        for i, r in enumerate(kept, start=1)
    ]
    return re_ranked, filtered_out


def retrieve_with_correction(
    query: str,
    retriever: Optional[BaseRetriever] = None,
    top_k: Optional[int] = None,
    threshold: Optional[float] = None,
    min_relevant: Optional[int] = None,
    max_corrections: Optional[int] = None,
    redundancy_threshold: Optional[float] = None,
) -> CorrectiveRetrievalReport:
    """
    Execute initial retrieval, filter irrelevant/redundant passages, and run at
    most `max_corrections` refined retrieval attempts when evidence is weak.
    """
    k = top_k if top_k is not None else DEFAULT_TOP_K
    rel_threshold = threshold if threshold is not None else RETRIEVAL_RELEVANCE_THRESHOLD
    min_needed = min_relevant if min_relevant is not None else RETRIEVAL_MIN_RELEVANT_CHUNKS
    max_retries = max(0, max_corrections if max_corrections is not None else RETRIEVAL_MAX_CORRECTION_ATTEMPTS)
    dup_threshold = (
        redundancy_threshold if redundancy_threshold is not None else RETRIEVAL_REDUNDANCY_THRESHOLD
    )

    if retriever is None:
        retriever = get_retriever()

    if retriever is None or not retriever.is_available():
        return CorrectiveRetrievalReport(
            query=query,
            refined_query=None,
            attempts=0,
            initial_count=0,
            filtered_out_count=0,
            sufficient_evidence=False,
            results=[],
            backend="unavailable",
            threshold=rel_threshold,
        )

    # Attempt 1: initial retrieval
    initial_results = retriever.search(query, top_k=k)
    backend_name = initial_results[0].retriever if initial_results else type(retriever).__name__
    all_candidates = list(initial_results)
    attempts = 1
    refined_query_used: Optional[str] = None

    verified, filtered_out = _filter_and_dedupe(all_candidates, rel_threshold, dup_threshold, k)

    # Bounded corrective retry if initial verified evidence is insufficient
    if len(verified) < min_needed and max_retries >= 1:
        candidate_refined = refine_query(query)
        retry_k = max(k + 2, k)
        # Always allow one corrective pass when evidence is below threshold,
        # even if the query wording stays similar, by searching wider top_k.
        refined_query_used = candidate_refined
        retry_results = retriever.search(candidate_refined, top_k=retry_k)
        attempts += 1
        if retry_results and backend_name == type(retriever).__name__:
            backend_name = retry_results[0].retriever
        all_candidates.extend(retry_results)
        verified, filtered_out = _filter_and_dedupe(all_candidates, rel_threshold, dup_threshold, k)
        logger.debug(
            "Corrective retrieval ran (attempts=%d, refined='%s', kept=%d, filtered=%d)",
            attempts,
            candidate_refined,
            len(verified),
            filtered_out,
        )

    return CorrectiveRetrievalReport(
        query=query,
        refined_query=refined_query_used,
        attempts=attempts,
        initial_count=len(initial_results),
        filtered_out_count=filtered_out,
        sufficient_evidence=len(verified) >= min_needed,
        results=verified,
        backend=backend_name,
        threshold=rel_threshold,
    )
