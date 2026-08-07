"""
app.services.retrieval.numpy_ret
─────────────────────────────────
NumPy in-memory fallback retriever.

Why this exists
───────────────
• Works even when ChromaDB's query API is unavailable / not installed.
• Useful for unit testing without a vector store.
• Transparent to the caller — same RetrievalResult contract.

How it works
────────────
1. On first search (lazy load), all embeddings + metadata are fetched
   from the corpus store (one call, cached for the process lifetime).
2. The query is embedded by app.services.embedder.
3. Cosine similarity is computed with NumPy:
       sim = (E @ q) / (||E|| * ||q||)
   where E is (n_chunks, dim) and q is (dim,).
4. Top-k indices are selected and wrapped in RetrievalResult.

No ChromaDB query API is called after the initial data load.
This module does NOT import chromadb — the data export goes through
chroma_store.export_all() which is the single allowed crossing point.
"""

from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np

from app.services.retrieval.base import BaseRetriever, RetrievalResult
from app.services import embedder as embedder_mod

logger = logging.getLogger(__name__)

_RETRIEVER_TAG = "numpy"


class NumpyRetriever(BaseRetriever):
    """
    Cosine-similarity retriever using NumPy only.

    Parameters
    ----------
    corpus_data : pre-loaded dict with keys
                  "ids", "embeddings", "documents", "metadatas".
                  If None, data is lazy-loaded from the default store.
    """

    def __init__(self, corpus_data: dict | None = None) -> None:
        self._corpus_data: dict | None = corpus_data
        self._ids:       list[str]        = []
        self._documents: list[str]        = []
        self._metadatas: list[dict]       = []
        self._matrix:    np.ndarray | None = None  # (n, dim) float32
        self._loaded = False

        if corpus_data is not None:
            self._build_index(corpus_data)

    # ── Lazy loader ───────────────────────────────────────────────────────────

    def _load(self) -> None:
        """Load corpus from the store on first use (lazy)."""
        if self._loaded:
            return
        from app.services import chroma_store as store_mod  # noqa: PLC0415
        data = store_mod.export_all()
        self._build_index(data)
        self._loaded = True

    def _build_index(self, data: dict) -> None:
        """Parse raw corpus data into numpy index."""
        self._ids       = data.get("ids",       [])
        self._documents = data.get("documents", [])
        self._metadatas = data.get("metadatas", [])
        embs            = data.get("embeddings", [])

        if embs is not None and len(embs) > 0:
            arr = np.array(embs, dtype=np.float32)
            # Pre-normalise rows so dot-product == cosine similarity
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms = np.where(norms == 0, 1.0, norms)   # avoid div-by-zero
            self._matrix = arr / norms
        else:
            self._matrix = None

        logger.info(
            "NumpyRetriever: indexed %d chunks (dim=%s)",
            len(self._ids),
            self._matrix.shape[1] if self._matrix is not None else "N/A",
        )
        self._loaded = True

    # ── BaseRetriever interface ───────────────────────────────────────────────

    def search(
        self,
        query: str,
        top_k: int = 5,
        source_filter: Optional[str] = None,
    ) -> List[RetrievalResult]:
        self._load()

        if self._matrix is None or len(self._ids) == 0:
            logger.warning("NumpyRetriever: corpus empty — returning []")
            return []

        # 1. Embed + normalise query vector
        q_vec = np.array(embedder_mod.embed_single(query), dtype=np.float32)
        q_norm = np.linalg.norm(q_vec)
        if q_norm == 0:
            return []
        q_vec /= q_norm   # unit vector

        # 2. Cosine similarities (dot product against pre-normalised matrix)
        sims = self._matrix @ q_vec   # shape (n,)

        # 3. Apply source_filter if requested
        if source_filter:
            mask = np.array(
                [m.get("source_id", "") == source_filter for m in self._metadatas],
                dtype=bool,
            )
            if not mask.any():
                return []
            sims = np.where(mask, sims, -np.inf)

        # 4. Top-k selection (stable sort for deterministic tie-breaking)
        effective_k = min(top_k, len(self._ids))
        top_indices = np.argpartition(sims, -effective_k)[-effective_k:]
        top_indices = top_indices[np.argsort(sims[top_indices])[::-1]]

        # 5. Build results — skip any entries masked to -inf by source_filter
        results: List[RetrievalResult] = []
        rank = 1
        for idx in top_indices:
            score = float(sims[idx])
            if score == -np.inf or score != score:   # -inf or NaN → masked
                continue
            score = float(np.clip(score, 0.0, 1.0))
            meta  = self._metadatas[idx]
            results.append(
                RetrievalResult(
                    chunk_id     = self._ids[idx],
                    text         = self._documents[idx],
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
            rank += 1

        return results

    def is_available(self) -> bool:
        self._load()
        return self._matrix is not None and len(self._ids) > 0
