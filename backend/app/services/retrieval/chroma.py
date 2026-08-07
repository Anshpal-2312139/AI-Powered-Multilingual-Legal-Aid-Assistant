"""
app.services.retrieval.chroma
──────────────────────────────
ChromaDB-backed retriever (primary backend).

Design rules
────────────
• All ChromaDB imports are LOCAL to this module — nothing leaks out.
• The public interface is purely BaseRetriever / RetrievalResult.
• Embedding is delegated to app.services.embedder (mockable in tests).
• chroma_store.semantic_search() is the only call to ChromaDB — keeping
  a thin boundary between the retrieval layer and the vector store.

Score conversion
────────────────
ChromaDB returns cosine DISTANCE (0 = identical, 2 = opposite).
We convert:  score = max(0.0, 1.0 - distance)
giving an intuitive 0→1 similarity scale.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from app.services.retrieval.base import BaseRetriever, RetrievalResult
from app.services import embedder as embedder_mod
from app.services import chroma_store as store_mod

logger = logging.getLogger(__name__)

_RETRIEVER_TAG = "chroma"


class ChromaRetriever(BaseRetriever):
    """
    Semantic retriever backed by ChromaDB HNSW index.

    Parameters
    ----------
    collection : optional pre-built ChromaDB collection (for testing).
                 If None, the default persistent collection is used.
    """

    def __init__(self, collection=None) -> None:
        self._collection = collection   # None → use default persistent store

    # ── BaseRetriever interface ───────────────────────────────────────────────

    def search(
        self,
        query: str,
        top_k: int = 5,
        source_filter: Optional[str] = None,
    ) -> List[RetrievalResult]:
        """Embed the query and run a cosine-similarity search in ChromaDB."""
        if not self.is_available():
            logger.warning("ChromaRetriever: corpus is empty — returning []")
            return []

        # 1. Embed the query (delegated — mockable in tests)
        query_vec: List[float] = embedder_mod.embed_single(query)

        # 2. Search via the store layer (only chroma_store is allowed to
        #    call chromadb APIs; this module never imports chromadb directly)
        raw = store_mod.semantic_search(
            query_embedding=query_vec,
            n_results=top_k,
            source_filter=source_filter,
            collection=self._collection,
        )

        # 3. Parse and normalise results
        results: List[RetrievalResult] = []
        ids       = raw.get("ids",       [[]])[0]
        documents = raw.get("documents", [[]])[0]
        metadatas = raw.get("metadatas", [[]])[0]
        distances = raw.get("distances", [[]])[0]

        for rank, (cid, doc, meta, dist) in enumerate(
            zip(ids, documents, metadatas, distances), start=1
        ):
            score = max(0.0, min(1.0, 1.0 - dist))   # cosine dist → similarity
            results.append(
                RetrievalResult(
                    chunk_id     = cid,
                    text         = doc,
                    source_id    = meta.get("source_id",    ""),
                    section      = meta.get("section",      ""),
                    chapter      = meta.get("chapter",      ""),
                    authority    = meta.get("authority",    ""),
                    jurisdiction = meta.get("jurisdiction", ""),
                    version      = meta.get("version",      ""),
                    doc_type     = meta.get("doc_type",     ""),
                    score        = round(score, 4),
                    retriever    = _RETRIEVER_TAG,
                    rank         = rank,
                )
            )

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]

    def is_available(self) -> bool:
        """True if the collection contains at least one chunk."""
        try:
            count = store_mod.count_documents(collection=self._collection)
            return count > 0
        except Exception:
            return False
