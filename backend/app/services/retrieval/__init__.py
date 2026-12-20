"""
app.services.retrieval — public API

Import everything you need from here.
The rest of the application must NOT import directly from
chroma.py, numpy_ret.py, or any ChromaDB module.

Usage
─────
    from app.services.retrieval import get_retriever, RetrievalResult

    retriever = get_retriever()
    results   = retriever.search("right to life", top_k=5)
    for r in results:
        print(r.score, r.section, r.text[:80])
"""

from app.services.retrieval.base import BaseRetriever, RetrievalResult
from app.services.retrieval.factory import get_retriever
from app.services.retrieval.corrective import (
    CorrectiveRetrievalReport,
    retrieve_with_correction,
    refine_query,
)

__all__ = [
    "BaseRetriever",
    "RetrievalResult",
    "get_retriever",
    "CorrectiveRetrievalReport",
    "retrieve_with_correction",
    "refine_query",
]
