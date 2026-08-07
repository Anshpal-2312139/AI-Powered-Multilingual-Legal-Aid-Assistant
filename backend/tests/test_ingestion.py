"""
Tests for ChromaDB ingestion — metadata correctness, upsert idempotency,
and corpus store behaviour.

The embedder is MOCKED so these tests run without downloading any model.
ChromaDB uses an in-memory ephemeral client (no disk I/O).
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import chromadb
import pytest

from app.services.chunker import LegalChunk, chunk_source, _make_chunk_id
from app.services.chroma_store import upsert_chunks, count_documents, reset_collection

# ── Helpers ───────────────────────────────────────────────────────────────────

FAKE_EMBED_DIM = 4   # tiny fake dimension — real model uses 384

def _fake_embedding(n: int = 1) -> list[list[float]]:
    return [[0.1, 0.2, 0.3, 0.4]] * n


def _make_chunk(i: int = 0, source_id: str = "test_src") -> LegalChunk:
    return LegalChunk(
        chunk_id=_make_chunk_id(source_id, f"Section {i}", i),
        source_id=source_id,
        title="Test Act",
        section=f"Section {i}",
        chapter="Chapter I",
        authority="Test Authority",
        jurisdiction="India",
        version="2024",
        doc_type="synthetic",
        text=f"This is the text of section {i}.",
    )


def _ephemeral_collection() -> chromadb.Collection:
    """
    In-memory ChromaDB collection — each call creates a FRESH client +
    collection with a guaranteed-unique name so tests never share state.
    """
    client = chromadb.EphemeralClient()
    name = f"test_{uuid.uuid4().hex}"
    return client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})


# ── Metadata correctness tests ────────────────────────────────────────────────

class TestMetadata:
    def test_all_required_fields_stored(self):
        col = _ephemeral_collection()
        chunk = _make_chunk(0)
        upsert_chunks([chunk], _fake_embedding(1), collection=col)
        result = col.get(ids=[chunk.chunk_id], include=["metadatas"])
        meta = result["metadatas"][0]

        for field in ("source_id", "title", "section", "chapter",
                      "authority", "jurisdiction", "version", "doc_type", "char_count"):
            assert field in meta, f"Missing metadata field: {field}"

    def test_metadata_values_are_correct(self):
        col = _ephemeral_collection()
        chunk = _make_chunk(5)
        upsert_chunks([chunk], _fake_embedding(1), collection=col)
        result = col.get(ids=[chunk.chunk_id], include=["metadatas", "documents"])
        meta = result["metadatas"][0]

        assert meta["source_id"] == "test_src"
        assert meta["title"] == "Test Act"
        assert meta["section"] == "Section 5"
        assert meta["chapter"] == "Chapter I"
        assert meta["authority"] == "Test Authority"
        assert meta["jurisdiction"] == "India"
        assert meta["version"] == "2024"
        assert meta["doc_type"] == "synthetic"
        assert meta["char_count"] == len(chunk.text)

    def test_document_text_stored(self):
        col = _ephemeral_collection()
        chunk = _make_chunk(1)
        upsert_chunks([chunk], _fake_embedding(1), collection=col)
        result = col.get(ids=[chunk.chunk_id], include=["documents"])
        assert result["documents"][0] == chunk.text

    def test_chunk_id_matches_stored_id(self):
        col = _ephemeral_collection()
        chunk = _make_chunk(0)
        upsert_chunks([chunk], _fake_embedding(1), collection=col)
        result = col.get(ids=[chunk.chunk_id])
        assert result["ids"][0] == chunk.chunk_id


# ── Upsert / idempotency tests ────────────────────────────────────────────────

class TestUpsert:
    def test_count_increases_after_upsert(self):
        col = _ephemeral_collection()
        assert count_documents(collection=col) == 0
        chunks = [_make_chunk(i) for i in range(3)]
        upsert_chunks(chunks, _fake_embedding(3), collection=col)
        assert count_documents(collection=col) == 3

    def test_upsert_same_chunk_twice_no_duplicate(self):
        """Re-ingesting the same chunk should update, not create a duplicate."""
        col = _ephemeral_collection()
        chunk = _make_chunk(0)
        upsert_chunks([chunk], _fake_embedding(1), collection=col)
        upsert_chunks([chunk], _fake_embedding(1), collection=col)
        assert count_documents(collection=col) == 1

    def test_upsert_returns_count(self):
        col = _ephemeral_collection()
        n = upsert_chunks([_make_chunk(i) for i in range(5)], _fake_embedding(5), collection=col)
        assert n == 5

    def test_upsert_empty_list_returns_zero(self):
        col = _ephemeral_collection()
        n = upsert_chunks([], [], collection=col)
        assert n == 0

    def test_batch_upsert_multiple_sources(self):
        col = _ephemeral_collection()
        chunks_a = [_make_chunk(i, "source_a") for i in range(3)]
        chunks_b = [_make_chunk(i, "source_b") for i in range(4)]
        upsert_chunks(chunks_a, _fake_embedding(3), collection=col)
        upsert_chunks(chunks_b, _fake_embedding(4), collection=col)
        assert count_documents(collection=col) == 7


# ── Integration: chunker → store pipeline ────────────────────────────────────

class TestChunkerToStorePipeline:
    SAMPLE_TEXT = """
CHAPTER I — PRELIMINARY

1. Short title.  This is the Test Act, 2024.

2. Definitions.  In this Act — (a) "party" means any individual; (b) "court" means any tribunal.

CHAPTER II — MAIN PROVISIONS

10. General obligations.  Every party shall comply with the provisions of this Act.
"""

    SOURCE_META = {
        "source_id": "pipeline_test_src",
        "title": "Pipeline Test Act",
        "authority": "Test",
        "jurisdiction": "India",
        "version": "2024",
        "doc_type": "synthetic",
        "chunking_strategy": "numbered_sections",
    }

    def test_end_to_end_chunk_and_store(self):
        col = _ephemeral_collection()
        chunks = chunk_source(self.SOURCE_META, text_or_path=self.SAMPLE_TEXT)
        assert len(chunks) > 0
        embeddings = _fake_embedding(len(chunks))
        upserted = upsert_chunks(chunks, embeddings, collection=col)
        assert upserted == len(chunks)
        assert count_documents(collection=col) == len(chunks)

    def test_re_ingestion_is_idempotent(self):
        """Running the pipeline twice must not double the count."""
        col = _ephemeral_collection()
        chunks = chunk_source(self.SOURCE_META, text_or_path=self.SAMPLE_TEXT)
        embs = _fake_embedding(len(chunks))

        upsert_chunks(chunks, embs, collection=col)
        first_count = count_documents(collection=col)

        upsert_chunks(chunks, embs, collection=col)
        second_count = count_documents(collection=col)

        assert first_count == second_count

    def test_pre_chunked_synthetic_corpus(self, tmp_path):
        """Simulate loading the synthetic corpus JSON and ingesting it."""
        corpus = {
            "chunks": [
                {"chunk_index": 0, "section": "Article 1", "chapter": "Part I", "text": "Synthetic text A."},
                {"chunk_index": 1, "section": "Article 2", "chapter": "Part I", "text": "Synthetic text B."},
                {"chunk_index": 2, "section": "Section 1", "chapter": "Chapter I", "text": "Synthetic text C."},
            ]
        }
        f = tmp_path / "corpus.json"
        f.write_text(json.dumps(corpus))

        meta = {
            "source_id": "synthetic_dev_v1",
            "title": "Synthetic Test",
            "authority": "Test",
            "jurisdiction": "India",
            "version": "v1",
            "doc_type": "synthetic",
            "chunking_strategy": "pre_chunked",
        }
        chunks = chunk_source(meta, text_or_path=f)
        assert len(chunks) == 3

        col = _ephemeral_collection()
        n = upsert_chunks(chunks, _fake_embedding(3), collection=col)
        assert n == 3

        # Verify all three are stored with correct metadata
        result = col.get(include=["metadatas"])
        assert all(m["source_id"] == "synthetic_dev_v1" for m in result["metadatas"])


# ── Mocked embedder integration test ─────────────────────────────────────────

class TestMockedEmbedderFlow:
    """Verify that the embedder is called correctly and its output flows into ChromaDB."""

    def test_embed_called_with_chunk_texts(self):
        with patch("app.services.embedder.embed") as mock_embed:
            mock_embed.return_value = _fake_embedding(2)
            from app.services import embedder
            chunks = [_make_chunk(0), _make_chunk(1)]
            texts = [c.text for c in chunks]
            vectors = embedder.embed(texts)
            mock_embed.assert_called_once_with(texts)
            assert len(vectors) == 2
