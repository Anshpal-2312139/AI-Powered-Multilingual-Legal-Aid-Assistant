"""
app.services.retrieval.tfidf
────────────────────────────
Ultra-lightweight pure-Python TF-IDF cosine retriever.

Zero ML dependencies (no PyTorch, no sentence-transformers, no ChromaDB).
Ideal for memory-constrained free cloud tiers (e.g. Render 512 MB RAM)
while remaining 100% compatible with BaseRetriever and Iterative Retrieval Correction.
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

from app.config import LEGAL_SOURCES_DIR
from app.services.retrieval.base import BaseRetriever, RetrievalResult

logger = logging.getLogger(__name__)

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "has", "have", "how", "in", "is", "it", "of", "on", "or",
    "shall", "that", "the", "their", "there", "this", "to", "was", "were",
    "what", "when", "where", "which", "who", "why", "with", "will", "any",
    "all", "not", "but", "may", "can", "such",
}


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [t for t in tokens if len(t) > 1 and t not in _STOP_WORDS]


class TfidfRetriever(BaseRetriever):
    """In-memory TF-IDF cosine similarity retriever over local JSON legal corpora."""

    def __init__(self, corpus_path: Optional[Path] = None, chunks: Optional[List[dict]] = None):
        self._docs: List[dict] = []
        self._idf: Dict[str, float] = {}
        self._doc_vectors: List[Dict[str, float]] = []
        self._doc_norms: List[float] = []

        if chunks is not None:
            self._docs = list(chunks)
        else:
            default_path = corpus_path or (LEGAL_SOURCES_DIR / "synthetic" / "sample_corpus.json")
            self._docs = self._load_json_corpus(default_path)

        if self._docs:
            self._build_index()

    @staticmethod
    def _load_json_corpus(path: Path) -> List[dict]:
        if not path.exists():
            logger.warning("TfidfRetriever: corpus file not found at %s", path)
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            meta = data.get("_meta", {})
            source_id = meta.get("source_id", path.stem)
            authority = meta.get("authority", "")
            jurisdiction = meta.get("jurisdiction", "India")
            version = meta.get("version", "")
            doc_type = meta.get("doc_type", "synthetic")
            docs = []
            for ch in data.get("chunks", []):
                idx = ch.get("chunk_index", 0)
                docs.append({
                    "chunk_id": ch.get("chunk_id") or f"{source_id}_c{idx}",
                    "text": ch.get("text", ""),
                    "source_id": ch.get("source_id", source_id),
                    "section": ch.get("section", ""),
                    "chapter": ch.get("chapter", ""),
                    "authority": ch.get("authority", authority),
                    "jurisdiction": ch.get("jurisdiction", jurisdiction),
                    "version": ch.get("version", version),
                    "doc_type": ch.get("doc_type", doc_type),
                })
            return docs
        except Exception as exc:
            logger.warning("TfidfRetriever: failed to load %s — %s", path, exc)
            return []

    def _build_index(self) -> None:
        n = len(self._docs)
        df: Counter = Counter()
        doc_tfs: List[Counter] = []

        for doc in self._docs:
            haystack = f"{doc.get('section', '')} {doc.get('chapter', '')} {doc.get('text', '')}"
            tf = Counter(_tokenize(haystack))
            doc_tfs.append(tf)
            for term in tf:
                df[term] += 1

        self._idf = {
            term: math.log((n + 1) / (count + 1)) + 1.0
            for term, count in df.items()
        }
        self._doc_vectors = []
        self._doc_norms = []
        for tf in doc_tfs:
            vec = {term: (1.0 + math.log(count)) * self._idf[term] for term, count in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values()))
            self._doc_vectors.append(vec)
            self._doc_norms.append(norm)

    def is_available(self) -> bool:
        return len(self._docs) > 0

    def search(
        self,
        query: str,
        top_k: int = 5,
        source_filter: Optional[str] = None,
    ) -> List[RetrievalResult]:
        if not self.is_available() or not (query or "").strip():
            return []

        q_tf = Counter(_tokenize(query))
        if not q_tf:
            return []

        q_vec = {
            term: (1.0 + math.log(count)) * self._idf.get(term, 1.0)
            for term, count in q_tf.items()
            if term in self._idf
        }
        if not q_vec:
            return []

        q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
        if q_norm == 0.0:
            return []

        scored: List[tuple[float, dict]] = []
        for doc, d_vec, d_norm in zip(self._docs, self._doc_vectors, self._doc_norms):
            if source_filter and doc.get("source_id") != source_filter:
                continue
            if d_norm == 0.0:
                continue
            dot = sum(w * d_vec.get(term, 0.0) for term, w in q_vec.items())
            if dot <= 0.0:
                continue
            # Scale cosine slightly toward [0, 1] comparable with dense similarity
            raw_cos = dot / (q_norm * d_norm)
            score = min(1.0, max(0.0, raw_cos * 1.45))
            scored.append((score, doc))

        scored.sort(key=lambda pair: pair[0], reverse=True)

        results: List[RetrievalResult] = []
        for rank, (score, doc) in enumerate(scored[:top_k], start=1):
            results.append(
                RetrievalResult(
                    chunk_id=doc["chunk_id"],
                    text=doc["text"],
                    source_id=doc["source_id"],
                    section=doc.get("section", ""),
                    chapter=doc.get("chapter", ""),
                    authority=doc.get("authority", ""),
                    jurisdiction=doc.get("jurisdiction", "India"),
                    version=doc.get("version", ""),
                    doc_type=doc.get("doc_type", "synthetic"),
                    score=round(score, 4),
                    retriever="tfidf",
                    rank=rank,
                )
            )
        return results
