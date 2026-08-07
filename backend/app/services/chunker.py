"""
Section-aware chunker for Indian legal documents.

Strategy overview
─────────────────
constitution_articles  → split on "Article N" / "ARTICLE N" headers
numbered_sections      → split on "N. Title of section" (IPC, CrPC, RTI …)
pre_chunked            → JSON already contains individual chunks (synthetic corpus)
plain_text             → fallback — fixed-size windows with overlap

Within each strategy, if a section's text exceeds MAX_CHUNK_CHARS it is
further split with CHUNK_OVERLAP_CHARS overlap so no context is lost.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from app.config import (
    CHUNK_OVERLAP_CHARS,
    MAX_CHUNK_CHARS,
)


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class LegalChunk:
    """A single text chunk with full provenance metadata."""
    chunk_id: str            # deterministic SHA-256 prefix
    source_id: str
    title: str
    section: str
    chapter: str
    authority: str
    jurisdiction: str
    version: str
    doc_type: str
    text: str
    char_count: int = field(init=False)

    def __post_init__(self):
        self.char_count = len(self.text)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_chunk_id(source_id: str, section: str, chunk_index: int) -> str:
    """Deterministic 20-char ID — same content always produces the same ID."""
    raw = f"{source_id}|{section}|{chunk_index}"
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def _split_long_text(text: str, max_chars: int, overlap: int) -> list[str]:
    """
    Split text that exceeds max_chars into overlapping windows.
    Tries to break at sentence boundaries ('. ') first.
    """
    if len(text) <= max_chars:
        return [text]

    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = start + max_chars
        if end >= len(text):
            pieces.append(text[start:])
            break
        # Try to break at last sentence end before the limit
        boundary = text.rfind(". ", start, end)
        if boundary == -1 or boundary <= start:
            boundary = end  # hard cut if no sentence boundary found
        else:
            boundary += 1  # include the period
        pieces.append(text[start:boundary].strip())
        start = max(start + 1, boundary - overlap)
    return [p for p in pieces if p]


# ── Regex patterns for Indian law ─────────────────────────────────────────────

# Constitution: "ARTICLE 1" / "Article 1A" etc.
_ARTICLE_RE = re.compile(
    r"(?:^|\n)\s*(?:ARTICLE|Article)\s+(\d+[A-Z]?)\b",
    re.MULTILINE,
)

# Chapters and Parts: "CHAPTER I — General Provisions" / "PART III — Fundamental Rights"
_CHAPTER_RE = re.compile(
    r"(?:^|\n)\s*(CHAPTER|Chapter|PART|Part)\s+([IVXLCDM\d]+)\s*(?:[-–—]\s*(.+))?",
    re.MULTILINE,
)

# Numbered sections: "302. Punishment for murder." / "3. Definitions."
_SECTION_RE = re.compile(
    r"(?:^|\n)\s*(\d+[A-Z]?)\.\s+([A-Z][^\n]{0,120})",
    re.MULTILINE,
)


# ── Chunking strategies ───────────────────────────────────────────────────────

def _chunk_by_articles(
    text: str, meta: dict, max_chars: int, overlap: int
) -> Iterator[LegalChunk]:
    """Split a Constitution-style document on Article headers."""
    matches = list(_ARTICLE_RE.finditer(text))
    if not matches:
        yield from _chunk_plain_text(text, meta, max_chars, overlap)
        return

    # Build chapter map: position → chapter heading
    chapter_map: dict[int, str] = {}
    for m in _CHAPTER_RE.finditer(text):
        keyword = m.group(1)   # "CHAPTER", "Chapter", "PART", "Part"
        num = m.group(2)
        name = (m.group(3) or "").strip()
        prefix = "Part" if keyword.upper() == "PART" else "Chapter"
        heading = f"{prefix} {num}" + (f" — {name}" if name else "")
        chapter_map[m.start()] = heading

    def _current_chapter(pos: int) -> str:
        chap = ""
        for p, h in sorted(chapter_map.items()):
            if p <= pos:
                chap = h
        return chap

    chunk_index = 0
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section_text = text[start:end].strip()
        section_label = f"Article {m.group(1)}"
        chapter_label = _current_chapter(start)

        for sub_text in _split_long_text(section_text, max_chars, overlap):
            yield LegalChunk(
                chunk_id=_make_chunk_id(meta["source_id"], section_label, chunk_index),
                source_id=meta["source_id"],
                title=meta["title"],
                section=section_label,
                chapter=chapter_label,
                authority=meta["authority"],
                jurisdiction=meta["jurisdiction"],
                version=meta["version"],
                doc_type=meta["doc_type"],
                text=sub_text,
            )
            chunk_index += 1


def _chunk_by_sections(
    text: str, meta: dict, max_chars: int, overlap: int
) -> Iterator[LegalChunk]:
    """Split a numbered-section statute (IPC, CrPC, RTI …) on 'N. Title' headers."""
    matches = list(_SECTION_RE.finditer(text))
    if not matches:
        yield from _chunk_plain_text(text, meta, max_chars, overlap)
        return

    chapter_map: dict[int, str] = {}
    for m in _CHAPTER_RE.finditer(text):
        keyword = m.group(1)
        num = m.group(2)
        name = (m.group(3) or "").strip()
        prefix = "Part" if keyword.upper() == "PART" else "Chapter"
        chapter_map[m.start()] = f"{prefix} {num}" + (f" — {name}" if name else "")

    def _current_chapter(pos: int) -> str:
        chap = ""
        for p, h in sorted(chapter_map.items()):
            if p <= pos:
                chap = h
        return chap

    chunk_index = 0
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section_text = text[start:end].strip()
        section_label = f"Section {m.group(1)} — {m.group(2).strip()}"
        chapter_label = _current_chapter(start)

        for sub_text in _split_long_text(section_text, max_chars, overlap):
            yield LegalChunk(
                chunk_id=_make_chunk_id(meta["source_id"], section_label, chunk_index),
                source_id=meta["source_id"],
                title=meta["title"],
                section=section_label,
                chapter=chapter_label,
                authority=meta["authority"],
                jurisdiction=meta["jurisdiction"],
                version=meta["version"],
                doc_type=meta["doc_type"],
                text=sub_text,
            )
            chunk_index += 1


def _chunk_plain_text(
    text: str, meta: dict, max_chars: int, overlap: int
) -> Iterator[LegalChunk]:
    """Fallback: fixed-size windows with overlap, no section detection."""
    pieces = _split_long_text(text, max_chars, overlap)
    for i, piece in enumerate(pieces):
        yield LegalChunk(
            chunk_id=_make_chunk_id(meta["source_id"], "chunk", i),
            source_id=meta["source_id"],
            title=meta["title"],
            section=f"Chunk {i + 1}",
            chapter="",
            authority=meta["authority"],
            jurisdiction=meta["jurisdiction"],
            version=meta["version"],
            doc_type=meta["doc_type"],
            text=piece,
        )


def _chunk_pre_chunked(json_path: Path, meta: dict) -> Iterator[LegalChunk]:
    """Load a pre-chunked JSON corpus (used for the synthetic dev corpus)."""
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    for raw in data["chunks"]:
        idx = raw["chunk_index"]
        section = raw.get("section", f"Chunk {idx}")
        chapter = raw.get("chapter", "")
        text = raw.get("text", "").strip()
        if not text:
            continue
        yield LegalChunk(
            chunk_id=_make_chunk_id(meta["source_id"], section, idx),
            source_id=meta["source_id"],
            title=meta["title"],
            section=section,
            chapter=chapter,
            authority=meta["authority"],
            jurisdiction=meta["jurisdiction"],
            version=meta["version"],
            doc_type=meta["doc_type"],
            text=text,
        )


# ── Public API ────────────────────────────────────────────────────────────────

STRATEGIES = {
    "constitution_articles": _chunk_by_articles,
    "numbered_sections": _chunk_by_sections,
    "plain_text": _chunk_plain_text,
}


def chunk_source(
    source_meta: dict,
    text_or_path: str | Path | None = None,
    *,
    max_chars: int = MAX_CHUNK_CHARS,
    overlap: int = CHUNK_OVERLAP_CHARS,
) -> list[LegalChunk]:
    """
    Main entry point.  Given a source metadata dict from registry.yaml and
    either raw text or a file path, return a list of LegalChunk objects.

    For 'pre_chunked' strategy, text_or_path must be the JSON file path.
    """
    strategy = source_meta.get("chunking_strategy", "plain_text")

    if strategy == "pre_chunked":
        assert isinstance(text_or_path, Path), "pre_chunked needs a Path to the JSON file"
        return list(_chunk_pre_chunked(text_or_path, source_meta))

    if isinstance(text_or_path, Path):
        text = text_or_path.read_text(encoding="utf-8")
    elif isinstance(text_or_path, str):
        text = text_or_path
    else:
        raise ValueError("text_or_path must be a string or Path")

    fn = STRATEGIES.get(strategy, _chunk_plain_text)
    return list(fn(text, source_meta, max_chars, overlap))
