"""
app.services.retrieval.base
────────────────────────────
Public interface contract for all retrieval backends.

Any new backend (BM25, Elasticsearch, etc.) only needs to:
  1. Subclass BaseRetriever
  2. Implement search() and is_available()
  3. Register in factory.py

Nothing outside the retrieval package depends on ChromaDB.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class RetrievalResult:
    """
    One retrieved chunk — backend-agnostic.

    score is normalised to [0.0, 1.0]:
      1.0 → perfect semantic match
      0.0 → completely unrelated

    retriever identifies which backend produced this result
    so callers can log / compare / debug.
    """
    chunk_id:    str             # stable deterministic ID from chunker
    text:        str             # raw chunk text
    source_id:   str             # e.g. "constitution_of_india_1950"
    section:     str             # e.g. "Article 21"
    chapter:     str             # e.g. "Part III — Fundamental Rights"
    authority:   str             # e.g. "Parliament of India"
    jurisdiction: str            # e.g. "India"
    version:     str             # e.g. "as amended up to 2023"
    doc_type:    str             # e.g. "constitution", "statute", "synthetic"
    score:       float           # semantic similarity [0, 1]
    retriever:   str             # "chroma" | "numpy"
    rank:        int  = 0        # 1-based rank in result set


class BaseRetriever(ABC):
    """
    Abstract retriever interface.

    All implementations MUST:
    - Accept a plain string query
    - Return a list of RetrievalResult sorted by score descending
    - Honour top_k (return AT MOST top_k results)
    - Be safe to call when the corpus is empty (return [])
    """

    @abstractmethod
    def search(
        self,
        query: str,
        top_k: int = 5,
        source_filter: Optional[str] = None,
    ) -> List[RetrievalResult]:
        """
        Semantic search over the legal corpus.

        Parameters
        ----------
        query         : natural language query string
        top_k         : maximum number of results to return
        source_filter : if given, restrict results to this source_id

        Returns
        -------
        List of RetrievalResult, sorted by score descending,
        length <= top_k.
        """

    @abstractmethod
    def is_available(self) -> bool:
        """
        Return True if the backend is ready to serve queries.
        False means the store is empty or unreachable.
        """

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} available={self.is_available()}>"
