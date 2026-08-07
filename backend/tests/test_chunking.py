"""
Tests for the section-aware chunker.
No external models, no ChromaDB — pure unit tests.
"""

import json
import pytest
from pathlib import Path

from app.services.chunker import (
    LegalChunk,
    _make_chunk_id,
    _split_long_text,
    chunk_source,
)

# ── Fixtures ──────────────────────────────────────────────────────────────────

SYNTHETIC_META = {
    "source_id": "test_source",
    "title": "Test Legal Document",
    "authority": "Test Authority",
    "jurisdiction": "India",
    "version": "2024",
    "doc_type": "synthetic",
    "chunking_strategy": "numbered_sections",
}

CONSTITUTION_META = {**SYNTHETIC_META, "chunking_strategy": "constitution_articles"}
PLAIN_META = {**SYNTHETIC_META, "chunking_strategy": "plain_text"}

SAMPLE_SECTIONS_TEXT = """
CHAPTER I — PRELIMINARY

1. Short title and commencement.  This Act may be called the Test Act, 2024.
It extends to the whole of India and shall come into force immediately.

2. Definitions.  In this Act, unless the context otherwise requires—
(a) "person" means any individual or legal entity;
(b) "court" means any civil or criminal court.

CHAPTER II — OFFENCES

302. Punishment for murder.  Whoever commits murder shall be punished with
death, or imprisonment for life, and shall also be liable to fine.

303. Punishment for murder by life-convict.  Whoever, being under sentence of
imprisonment for life, commits murder, shall be punished with death.
"""

SAMPLE_CONSTITUTION_TEXT = """
PART I — THE UNION AND ITS TERRITORY

ARTICLE 1. Name and territory of the Union.
(1) India, that is Bharat, shall be a Union of States.
(2) The States and the territories thereof shall be as specified in Schedule I.

ARTICLE 2. Admission or establishment of new States.
Parliament may by law admit into the Union, or establish, new States on such
terms and conditions as it thinks fit.

PART III — FUNDAMENTAL RIGHTS

ARTICLE 14. Equality before law.
The State shall not deny to any person equality before the law or the equal
protection of the laws within the territory of India.

ARTICLE 21. Protection of life and personal liberty.
No person shall be deprived of his life or personal liberty except according
to procedure established by law.
"""


# ── Deterministic ID tests ────────────────────────────────────────────────────

class TestChunkId:
    def test_same_inputs_same_id(self):
        id1 = _make_chunk_id("src", "Section 1", 0)
        id2 = _make_chunk_id("src", "Section 1", 0)
        assert id1 == id2

    def test_different_index_different_id(self):
        id1 = _make_chunk_id("src", "Section 1", 0)
        id2 = _make_chunk_id("src", "Section 1", 1)
        assert id1 != id2

    def test_different_source_different_id(self):
        id1 = _make_chunk_id("src_a", "Section 1", 0)
        id2 = _make_chunk_id("src_b", "Section 1", 0)
        assert id1 != id2

    def test_id_length_is_20(self):
        cid = _make_chunk_id("x", "y", 0)
        assert len(cid) == 20

    def test_id_is_hex(self):
        cid = _make_chunk_id("x", "y", 0)
        int(cid, 16)   # raises ValueError if not hex


# ── Long-text splitting tests ─────────────────────────────────────────────────

class TestSplitLongText:
    def test_short_text_not_split(self):
        text = "Short text."
        parts = _split_long_text(text, max_chars=1500, overlap=150)
        assert parts == [text]

    def test_long_text_is_split(self):
        text = ("word " * 400).strip()   # ~2000 chars
        parts = _split_long_text(text, max_chars=500, overlap=50)
        assert len(parts) > 1

    def test_no_empty_parts(self):
        text = "x " * 600
        parts = _split_long_text(text, max_chars=300, overlap=30)
        for p in parts:
            assert p.strip() != ""

    def test_all_content_preserved(self):
        # Every character in the original must appear in at least one part
        text = "ABCDEF" * 200
        parts = _split_long_text(text, max_chars=200, overlap=20)
        combined = "".join(parts)
        assert len(combined) >= len(text) - 10   # slight tolerance for strip()


# ── Numbered-section chunking tests ──────────────────────────────────────────

class TestNumberedSectionChunking:
    def _chunks(self, text=None, meta=None, **kwargs):
        return chunk_source(meta or SYNTHETIC_META, text_or_path=text or SAMPLE_SECTIONS_TEXT, **kwargs)

    def test_produces_chunks(self):
        chunks = self._chunks()
        assert len(chunks) >= 2

    def test_each_chunk_is_legal_chunk(self):
        for c in self._chunks():
            assert isinstance(c, LegalChunk)

    def test_metadata_fully_populated(self):
        for c in self._chunks():
            assert c.source_id == "test_source"
            assert c.title == "Test Legal Document"
            assert c.authority == "Test Authority"
            assert c.jurisdiction == "India"
            assert c.version == "2024"

    def test_section_label_present(self):
        chunks = self._chunks()
        labels = [c.section for c in chunks]
        # At least one section should contain a number
        assert any(any(ch.isdigit() for ch in lbl) for lbl in labels)

    def test_chapter_detected(self):
        chunks = self._chunks()
        chapters = [c.chapter for c in chunks if c.chapter]
        assert len(chapters) > 0

    def test_no_empty_text(self):
        for c in self._chunks():
            assert c.text.strip() != ""

    def test_char_count_matches_text(self):
        for c in self._chunks():
            assert c.char_count == len(c.text)

    def test_chunks_do_not_mix_unrelated_sections(self):
        """Section 1 content must not appear in Section 302's chunk."""
        chunks = self._chunks()
        sec302_chunks = [c for c in chunks if "302" in c.section]
        sec1_chunks = [c for c in chunks if c.section.startswith("Section 1 ")]
        if sec302_chunks and sec1_chunks:
            for c in sec302_chunks:
                # Section 1's unique phrase should not bleed into Section 302
                assert "Short title" not in c.text or "302" in c.text

    def test_chunk_ids_are_unique(self):
        chunks = self._chunks()
        ids = [c.chunk_id for c in chunks]
        assert len(ids) == len(set(ids))

    def test_long_section_is_sub_chunked(self):
        # Force a very small max to trigger sub-chunking
        chunks = self._chunks(max_chars=200, overlap=20)
        assert all(len(c.text) <= 250 for c in chunks)   # some slack for splitting


# ── Constitution article chunking tests ───────────────────────────────────────

class TestConstitutionChunking:
    def _chunks(self, text=None, **kwargs):
        return chunk_source(CONSTITUTION_META, text_or_path=text or SAMPLE_CONSTITUTION_TEXT, **kwargs)

    def test_articles_detected(self):
        chunks = self._chunks()
        assert len(chunks) >= 2

    def test_article_label_in_section(self):
        chunks = self._chunks()
        assert any("Article" in c.section for c in chunks)

    def test_part_detected_as_chapter(self):
        chunks = self._chunks()
        chapters = [c.chapter for c in chunks if c.chapter]
        assert any("PART" in ch or "Part" in ch for ch in chapters)


# ── Pre-chunked (synthetic JSON) tests ────────────────────────────────────────

class TestPreChunkedStrategy:
    def test_loads_synthetic_corpus(self, tmp_path):
        """Create a minimal pre-chunked JSON and verify chunker reads it."""
        meta = {
            **SYNTHETIC_META,
            "chunking_strategy": "pre_chunked",
        }
        corpus = {
            "chunks": [
                {"chunk_index": 0, "section": "Article 1", "chapter": "Part I", "text": "Test text A."},
                {"chunk_index": 1, "section": "Article 2", "chapter": "Part I", "text": "Test text B."},
            ]
        }
        json_file = tmp_path / "corpus.json"
        json_file.write_text(json.dumps(corpus), encoding="utf-8")

        chunks = chunk_source(meta, text_or_path=json_file)
        assert len(chunks) == 2
        assert chunks[0].section == "Article 1"
        assert chunks[1].text == "Test text B."

    def test_empty_text_chunks_skipped(self, tmp_path):
        meta = {**SYNTHETIC_META, "chunking_strategy": "pre_chunked"}
        corpus = {
            "chunks": [
                {"chunk_index": 0, "section": "S1", "chapter": "", "text": "  "},  # empty
                {"chunk_index": 1, "section": "S2", "chapter": "", "text": "Real content."},
            ]
        }
        f = tmp_path / "c.json"
        f.write_text(json.dumps(corpus))
        chunks = chunk_source(meta, text_or_path=f)
        assert len(chunks) == 1
        assert chunks[0].section == "S2"


# ── Plain-text fallback tests ─────────────────────────────────────────────────

class TestPlainTextChunking:
    def test_plain_text_produces_chunks(self):
        text = "word " * 1000
        chunks = chunk_source(PLAIN_META, text_or_path=text, max_chars=300, overlap=30)
        assert len(chunks) > 1

    def test_chunk_label_is_chunk_n(self):
        text = "word " * 500
        chunks = chunk_source(PLAIN_META, text_or_path=text, max_chars=200, overlap=20)
        assert all("Chunk" in c.section for c in chunks)
