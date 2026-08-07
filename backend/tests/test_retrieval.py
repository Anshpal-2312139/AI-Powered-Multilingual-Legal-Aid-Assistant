"""
tests/test_retrieval.py
────────────────────────
Retrieval engine tests — Phase 4.

Design
──────
• The embedding model is MOCKED throughout — tests run in <2s without
  downloading any model or hitting HuggingFace.
• ChromaDB is used via EphemeralClient (in-memory, no disk I/O).
• NumpyRetriever is tested with pure numpy arrays — zero ChromaDB calls.
• Each test class is fully self-contained.

Coverage
────────
1.  RetrievalResult contract (frozen dataclass, fields, score range)
2.  ChromaRetriever — search, top_k, source_filter, empty corpus
3.  NumpyRetriever  — search, top_k, source_filter, empty corpus
4.  Score normalisation (cosine distance → similarity)
5.  Retriever fallback via factory
6.  Interface compatibility (same results shape for both backends)
"""

from __future__ import annotations

import uuid
from typing import List
from unittest.mock import patch

import chromadb
import numpy as np
import pytest

from app.services.retrieval.base import BaseRetriever, RetrievalResult
from app.services.retrieval.chroma import ChromaRetriever
from app.services.retrieval.numpy_ret import NumpyRetriever
from app.services.retrieval.factory import get_retriever
from app.services.chroma_store import upsert_chunks, export_all
from app.services.chunker import LegalChunk, _make_chunk_id

# ── Constants ──────────────────────────────────────────────────────────────────

DIM = 4   # tiny embedding dimension for tests

# Known corpus chunks — 3 on fundamental rights, 2 on criminal law
CHUNKS = [
    {
        "source_id": "constitution",
        "section":   "Article 21",
        "chapter":   "Part III — Fundamental Rights",
        "text":      "No person shall be deprived of his life or personal liberty "
                     "except according to procedure established by law.",
        "embedding": [0.9, 0.1, 0.0, 0.0],   # "life liberty" cluster
    },
    {
        "source_id": "constitution",
        "section":   "Article 14",
        "chapter":   "Part III — Fundamental Rights",
        "text":      "The State shall not deny to any person equality before the "
                     "law or the equal protection of the laws within the territory of India.",
        "embedding": [0.8, 0.2, 0.0, 0.0],   # "equality" cluster
    },
    {
        "source_id": "constitution",
        "section":   "Preamble",
        "chapter":   "Preamble",
        "text":      "We, the people of India, having solemnly resolved to constitute "
                     "India into a sovereign democratic republic...",
        "embedding": [0.6, 0.4, 0.0, 0.0],
    },
    {
        "source_id": "ipc",
        "section":   "Section 302 — Murder",
        "chapter":   "Chapter XVI",
        "text":      "Whoever commits murder shall be punished with death, or "
                     "imprisonment for life, and shall also be liable to fine.",
        "embedding": [0.0, 0.0, 0.9, 0.1],   # "criminal" cluster
    },
    {
        "source_id": "ipc",
        "section":   "Section 420 — Cheating",
        "chapter":   "Chapter XVII",
        "text":      "Whoever cheats and thereby dishonestly induces the person "
                     "deceived to deliver any property shall be punished.",
        "embedding": [0.0, 0.0, 0.7, 0.3],   # "criminal" cluster
    },
]

# Query embeddings that align with the known clusters
QUERY_FUNDAMENTAL_RIGHTS = [0.95, 0.05, 0.0, 0.0]   # should hit Art 21, Art 14
QUERY_CRIMINAL_LAW        = [0.0, 0.0, 0.95, 0.05]  # should hit Sec 302, Sec 420
QUERY_UNRELATED           = [0.0, 1.0, 0.0, 0.0]    # low score for all


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _fresh_collection() -> chromadb.Collection:
    client = chromadb.EphemeralClient()
    return client.get_or_create_collection(
        f"test_{uuid.uuid4().hex}", metadata={"hnsw:space": "cosine"}
    )


def _legal_chunk(chunk_data: dict, idx: int) -> LegalChunk:
    return LegalChunk(
        chunk_id     = _make_chunk_id(chunk_data["source_id"], chunk_data["section"], idx),
        source_id    = chunk_data["source_id"],
        title        = "Test Document",
        section      = chunk_data["section"],
        chapter      = chunk_data["chapter"],
        authority    = "Test Authority",
        jurisdiction = "India",
        version      = "2024",
        doc_type     = "synthetic",
        text         = chunk_data["text"],
    )


def _populated_collection() -> chromadb.Collection:
    """EphemeralClient collection pre-populated with CHUNKS."""
    col = _fresh_collection()
    legal_chunks = [_legal_chunk(c, i) for i, c in enumerate(CHUNKS)]
    embeddings   = [c["embedding"] for c in CHUNKS]
    upsert_chunks(legal_chunks, embeddings, collection=col)
    return col


def _numpy_corpus() -> dict:
    """Build corpus_data dict for NumpyRetriever from CHUNKS."""
    legal_chunks = [_legal_chunk(c, i) for i, c in enumerate(CHUNKS)]
    ids        = [lc.chunk_id for lc in legal_chunks]
    documents  = [c["text"] for c in CHUNKS]
    embeddings = [c["embedding"] for c in CHUNKS]
    metadatas  = [
        {
            "source_id":    lc.source_id,
            "section":      lc.section,
            "chapter":      lc.chapter,
            "authority":    lc.authority,
            "jurisdiction": lc.jurisdiction,
            "version":      lc.version,
            "doc_type":     lc.doc_type,
            "char_count":   lc.char_count,
        }
        for lc in legal_chunks
    ]
    return {"ids": ids, "embeddings": embeddings,
            "documents": documents, "metadatas": metadatas}


# ── Helper: mock embedder with a fixed vector ─────────────────────────────────

def _mock_embedder(query_vec: list):
    """
    Return a context manager that patches embedder.embed_single
    to return query_vec regardless of the query string.
    """
    return patch(
        "app.services.embedder.embed_single",
        return_value=query_vec,
    )


# ══════════════════════════════════════════════════════════════════════════════
# 1. RetrievalResult contract
# ══════════════════════════════════════════════════════════════════════════════

class TestRetrievalResult:
    def _make(self, score=0.9, retriever="chroma"):
        return RetrievalResult(
            chunk_id="abc123", text="Sample text",
            source_id="constitution", section="Article 21",
            chapter="Part III", authority="Parliament",
            jurisdiction="India", version="2024",
            doc_type="constitution", score=score,
            retriever=retriever, rank=1,
        )

    def test_is_frozen(self):
        r = self._make()
        with pytest.raises((AttributeError, TypeError)):
            r.score = 0.5  # type: ignore

    def test_score_in_range(self):
        r = self._make(score=0.75)
        assert 0.0 <= r.score <= 1.0

    def test_fields_accessible(self):
        r = self._make()
        assert r.chunk_id == "abc123"
        assert r.source_id == "constitution"
        assert r.section == "Article 21"
        assert r.retriever == "chroma"

    def test_rank_defaults_to_zero(self):
        r = RetrievalResult(
            chunk_id="x", text="t", source_id="s", section="s",
            chapter="c", authority="a", jurisdiction="j",
            version="v", doc_type="d", score=0.5, retriever="chroma",
        )
        assert r.rank == 0


# ══════════════════════════════════════════════════════════════════════════════
# 2. ChromaRetriever tests
# ══════════════════════════════════════════════════════════════════════════════

class TestChromaRetriever:

    def test_is_available_with_data(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        assert r.is_available() is True

    def test_is_available_empty(self):
        col = _fresh_collection()
        r = ChromaRetriever(collection=col)
        assert r.is_available() is False

    def test_empty_corpus_returns_empty_list(self):
        col = _fresh_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life")
        assert results == []

    def test_returns_list_of_retrieval_results(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life")
        assert isinstance(results, list)
        assert all(isinstance(x, RetrievalResult) for x in results)

    def test_top_k_honoured(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=2)
        assert len(results) <= 2

    def test_results_sorted_by_score_descending(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5)
        scores = [x.score for x in results]
        assert scores == sorted(scores, reverse=True)

    def test_score_between_0_and_1(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5)
        for res in results:
            assert 0.0 <= res.score <= 1.0, f"Score out of range: {res.score}"

    def test_retriever_tag_is_chroma(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=1)
        assert results[0].retriever == "chroma"

    def test_fundamental_rights_query_hits_constitution(self):
        """A 'life and liberty' query should retrieve constitutional chunks."""
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life and personal liberty", top_k=3)
        sources = [res.source_id for res in results]
        assert "constitution" in sources

    def test_criminal_law_query_hits_ipc(self):
        """A criminal law query should retrieve IPC chunks."""
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_CRIMINAL_LAW):
            results = r.search("punishment for murder", top_k=3)
        sources = [res.source_id for res in results]
        assert "ipc" in sources

    def test_source_filter_restricts_results(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5, source_filter="ipc")
        assert all(res.source_id == "ipc" for res in results)

    def test_metadata_fields_populated(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=1)
        res = results[0]
        assert res.chunk_id != ""
        assert res.text != ""
        assert res.section != ""
        assert res.jurisdiction == "India"

    def test_rank_starts_at_1(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=3)
        assert results[0].rank == 1

    def test_all_result_fields_non_empty(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5)
        for res in results:
            assert res.chunk_id
            assert res.text
            assert res.source_id


# ══════════════════════════════════════════════════════════════════════════════
# 3. NumpyRetriever tests
# ══════════════════════════════════════════════════════════════════════════════

class TestNumpyRetriever:

    def test_is_available_with_data(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        assert r.is_available() is True

    def test_is_available_empty(self):
        r = NumpyRetriever(corpus_data={"ids": [], "embeddings": [],
                                        "documents": [], "metadatas": []})
        assert r.is_available() is False

    def test_empty_corpus_returns_empty_list(self):
        r = NumpyRetriever(corpus_data={"ids": [], "embeddings": [],
                                        "documents": [], "metadatas": []})
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life")
        assert results == []

    def test_returns_list_of_retrieval_results(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life")
        assert isinstance(results, list)
        assert all(isinstance(x, RetrievalResult) for x in results)

    def test_top_k_honoured(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=2)
        assert len(results) <= 2

    def test_results_sorted_by_score_descending(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5)
        scores = [x.score for x in results]
        assert scores == sorted(scores, reverse=True)

    def test_score_between_0_and_1(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5)
        for res in results:
            assert 0.0 <= res.score <= 1.0, f"Score out of range: {res.score}"

    def test_retriever_tag_is_numpy(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=1)
        assert results[0].retriever == "numpy"

    def test_fundamental_rights_query_hits_constitution(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life and personal liberty", top_k=3)
        top_source = results[0].source_id
        assert top_source == "constitution"

    def test_criminal_law_query_hits_ipc(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_CRIMINAL_LAW):
            results = r.search("punishment for murder", top_k=3)
        top_source = results[0].source_id
        assert top_source == "ipc"

    def test_source_filter_restricts_results(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5, source_filter="ipc")
        assert all(res.source_id == "ipc" for res in results)

    def test_source_filter_no_match_returns_empty(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("query", top_k=5, source_filter="nonexistent_source")
        assert results == []

    def test_metadata_fields_populated(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=1)
        res = results[0]
        assert res.chunk_id != ""
        assert res.text != ""
        assert res.section != ""

    def test_zero_query_vector_returns_empty(self):
        """A zero-norm query vector should not crash and return []."""
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder([0.0, 0.0, 0.0, 0.0]):
            results = r.search("empty query")
        assert results == []

    def test_numpy_cosine_correctness(self):
        """
        Article 21's embedding [0.9, 0.1, 0.0, 0.0] should score higher
        than Section 302's embedding [0.0, 0.0, 0.9, 0.1] against a
        fundamental-rights query [0.95, 0.05, 0.0, 0.0].
        """
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=5)
        art21_score = next(
            (res.score for res in results if "21" in res.section), None
        )
        sec302_score = next(
            (res.score for res in results if "302" in res.section), None
        )
        assert art21_score is not None
        assert sec302_score is not None
        assert art21_score > sec302_score


# ══════════════════════════════════════════════════════════════════════════════
# 4. Interface compatibility between backends
# ══════════════════════════════════════════════════════════════════════════════

class TestInterfaceCompatibility:
    """Verify both backends expose the same result shape."""

    def _chroma_results(self):
        col = _populated_collection()
        r = ChromaRetriever(collection=col)
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            return r.search("right to life", top_k=3)

    def _numpy_results(self):
        r = NumpyRetriever(corpus_data=_numpy_corpus())
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            return r.search("right to life", top_k=3)

    def test_both_return_retrieval_results(self):
        for results in [self._chroma_results(), self._numpy_results()]:
            assert all(isinstance(x, RetrievalResult) for x in results)

    def test_both_return_same_chunk_count(self):
        assert len(self._chroma_results()) == len(self._numpy_results())

    def test_both_sorted_descending(self):
        for results in [self._chroma_results(), self._numpy_results()]:
            scores = [r.score for r in results]
            assert scores == sorted(scores, reverse=True)

    def test_both_honour_top_k(self):
        col = _populated_collection()
        rc = ChromaRetriever(collection=col)
        rn = NumpyRetriever(corpus_data=_numpy_corpus())
        for r in (rc, rn):
            with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
                res = r.search("query", top_k=2)
            assert len(res) <= 2

    def test_top_result_semantically_matches(self):
        """
        Both backends should identify constitution chunks as top results
        for a fundamental rights query.
        """
        chroma_top = self._chroma_results()[0].source_id
        numpy_top  = self._numpy_results()[0].source_id
        assert chroma_top == "constitution"
        assert numpy_top  == "constitution"


# ══════════════════════════════════════════════════════════════════════════════
# 5. Factory tests
# ══════════════════════════════════════════════════════════════════════════════

class TestRetrieverFactory:

    def test_factory_returns_base_retriever(self):
        col = _populated_collection()
        r = get_retriever("chroma", collection=col)
        assert isinstance(r, BaseRetriever)

    def test_factory_chroma_prefers_chroma(self):
        col = _populated_collection()
        r = get_retriever("chroma", collection=col)
        assert isinstance(r, ChromaRetriever)

    def test_factory_numpy_prefers_numpy(self):
        r = get_retriever("numpy", corpus_data=_numpy_corpus())
        assert isinstance(r, NumpyRetriever)

    def test_factory_chroma_fallback_to_numpy_when_empty(self):
        """
        When ChromaDB is empty, factory should fall back to NumpyRetriever
        if numpy corpus_data is provided.
        """
        empty_col = _fresh_collection()
        r = get_retriever("chroma", collection=empty_col,
                          corpus_data=_numpy_corpus())
        # Should have fallen back to numpy since chroma is empty
        assert isinstance(r, NumpyRetriever)

    def test_factory_returns_none_when_both_empty(self):
        empty_col = _fresh_collection()
        empty_numpy = {"ids": [], "embeddings": [], "documents": [], "metadatas": []}
        r = get_retriever("chroma", collection=empty_col, corpus_data=empty_numpy)
        assert r is None


# ══════════════════════════════════════════════════════════════════════════════
# 6. ChromaDB export_all integration
# ══════════════════════════════════════════════════════════════════════════════

class TestExportAll:

    def test_export_from_populated_collection(self):
        col = _populated_collection()
        data = export_all(collection=col)
        assert len(data["ids"]) == len(CHUNKS)
        assert len(data["embeddings"]) == len(CHUNKS)
        assert len(data["documents"]) == len(CHUNKS)
        assert len(data["metadatas"]) == len(CHUNKS)

    def test_export_from_empty_collection(self):
        col = _fresh_collection()
        data = export_all(collection=col)
        assert data == {"ids": [], "embeddings": [], "documents": [], "metadatas": []}

    def test_exported_data_powers_numpy_retriever(self):
        """NumpyRetriever built from export_all output should work correctly."""
        col = _populated_collection()
        data = export_all(collection=col)
        r = NumpyRetriever(corpus_data=data)
        assert r.is_available() is True
        with _mock_embedder(QUERY_FUNDAMENTAL_RIGHTS):
            results = r.search("right to life", top_k=3)
        assert len(results) > 0
        assert results[0].source_id == "constitution"
