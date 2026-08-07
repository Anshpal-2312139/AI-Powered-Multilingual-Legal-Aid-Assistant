"""
scripts/ingest_corpus.py — Legal Knowledge Base Ingestion Pipeline
══════════════════════════════════════════════════════════════════════

Usage
─────
  # From the project root (legal-aid-assistant/):
  python -m scripts.ingest_corpus               # ingest all ready + synthetic
  python -m scripts.ingest_corpus --reset       # wipe collection then ingest
  python -m scripts.ingest_corpus --dry-run     # show what would be ingested
  python -m scripts.ingest_corpus --source constitution_of_india_1950

  # Or run directly from backend/:
  cd backend
  python scripts/ingest_corpus.py --reset

Environment variables
──────────────────────
  EMBEDDING_MODEL   (default: all-MiniLM-L6-v2)
  CHROMA_COLLECTION (default: legal_corpus)
  MAX_CHUNK_CHARS   (default: 1500)
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import yaml

# ── Path setup so this script works both as a module and directly ─────────────
_SCRIPT_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _SCRIPT_DIR.parent
sys.path.insert(0, str(_BACKEND_DIR))

from app.config import (  # noqa: E402
    CHROMA_COLLECTION,
    EMBEDDING_MODEL,
    LEGAL_SOURCES_DIR,
    REGISTRY_PATH,
)
from app.services import chunker as chunker_mod
from app.services import chroma_store as store_mod
from app.services import embedder as embedder_mod

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ingest")

BATCH_SIZE = 64   # embed & upsert N chunks at a time


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_registry() -> list[dict]:
    if not REGISTRY_PATH.exists():
        logger.error("Registry not found: %s", REGISTRY_PATH)
        sys.exit(1)
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("sources", [])


def _load_text_for_source(source: dict) -> str | None:
    """
    Load the raw text for a non-pre_chunked source.
    Returns None if the file cannot be loaded.
    """
    rel_path: str = source.get("path", "")
    abs_path: Path = LEGAL_SOURCES_DIR / rel_path

    if not abs_path.exists():
        logger.warning("  ✗ File not found: %s", abs_path)
        return None

    suffix = abs_path.suffix.lower()
    if suffix == ".txt":
        return abs_path.read_text(encoding="utf-8")
    elif suffix == ".pdf":
        try:
            from pypdf import PdfReader  # noqa: PLC0415
            reader = PdfReader(str(abs_path))
            pages = [p.extract_text() or "" for p in reader.pages]
            return "\n".join(pages)
        except Exception as exc:
            logger.error("  ✗ Could not read PDF %s: %s", abs_path, exc)
            return None
    else:
        logger.warning("  ✗ Unsupported file type: %s", suffix)
        return None


def _process_source(
    source: dict,
    collection,
    dry_run: bool,
) -> tuple[int, int]:
    """
    Chunk → embed → upsert one source.
    Returns (chunks_processed, chunks_upserted).
    """
    sid = source["source_id"]
    strategy = source.get("chunking_strategy", "plain_text")
    status = source.get("status", "")

    logger.info("Processing: %s  [%s / %s]", sid, status, strategy)

    # ── Load content ──────────────────────────────────────────────────────────
    if strategy == "pre_chunked":
        abs_path = LEGAL_SOURCES_DIR / source["path"]
        chunks = chunker_mod.chunk_source(source, text_or_path=abs_path)
    else:
        text = _load_text_for_source(source)
        if text is None:
            return 0, 0
        chunks = chunker_mod.chunk_source(source, text_or_path=text)

    if not chunks:
        logger.warning("  ✗ No chunks produced for %s", sid)
        return 0, 0

    logger.info("  → %d chunks produced", len(chunks))

    if dry_run:
        for c in chunks[:3]:
            logger.info("    [DRY-RUN] %s | %s | %d chars", c.section, c.chapter, c.char_count)
        if len(chunks) > 3:
            logger.info("    … (%d more)", len(chunks) - 3)
        return len(chunks), 0

    # ── Embed + upsert in batches ─────────────────────────────────────────────
    total_upserted = 0
    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i : i + BATCH_SIZE]
        texts = [c.text for c in batch]
        embeddings = embedder_mod.embed(texts)
        store_mod.upsert_chunks(batch, embeddings, collection=collection)
        total_upserted += len(batch)
        logger.info("  → Batch %d/%d upserted", i // BATCH_SIZE + 1, -(-len(chunks) // BATCH_SIZE))

    return len(chunks), total_upserted


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Legal corpus ingestion pipeline")
    parser.add_argument("--reset",    action="store_true", help="Wipe ChromaDB collection before ingesting")
    parser.add_argument("--dry-run",  action="store_true", help="Show what would be ingested, don't write")
    parser.add_argument("--source",   default=None,        help="Ingest only this source_id")
    args = parser.parse_args()

    logger.info("═══════════════════════════════════════════════")
    logger.info(" Legal Corpus Ingestion — %s", EMBEDDING_MODEL)
    logger.info(" Collection  : %s", CHROMA_COLLECTION)
    logger.info(" Dry-run     : %s", args.dry_run)
    logger.info(" Reset first : %s", args.reset)
    logger.info("═══════════════════════════════════════════════")

    sources = _load_registry()
    logger.info("Registry loaded — %d sources total", len(sources))

    # Filter by --source if given
    if args.source:
        sources = [s for s in sources if s["source_id"] == args.source]
        if not sources:
            logger.error("Source '%s' not found in registry.", args.source)
            sys.exit(1)

    # Filter to ingestable statuses
    ingestable = [s for s in sources if s.get("status") in ("ready", "synthetic")]
    skipped = [s for s in sources if s.get("status") == "requires_download"]

    if skipped:
        logger.info("\nSKIPPED (requires_download) — obtain files per registry instructions:")
        for s in skipped:
            logger.info("  • %-45s  %s", s["source_id"], s.get("path", ""))

    if not ingestable:
        logger.info("\nNo ingestable sources found. Exiting.")
        return

    # Optionally reset the collection
    collection = None
    if not args.dry_run:
        if args.reset:
            logger.info("\nResetting ChromaDB collection…")
            store_mod.reset_collection()
        collection = store_mod.get_collection()

    # Ingest
    t0 = time.perf_counter()
    total_chunks = total_upserted = 0
    for source in ingestable:
        c, u = _process_source(source, collection, dry_run=args.dry_run)
        total_chunks += c
        total_upserted += u

    elapsed = time.perf_counter() - t0
    final_count = store_mod.count_documents() if not args.dry_run and collection else "N/A (dry-run)"

    logger.info("\n═══════════════════════════════════════════════")
    logger.info(" Ingestion complete in %.1fs", elapsed)
    logger.info(" Chunks processed : %d", total_chunks)
    logger.info(" Chunks upserted  : %d", total_upserted)
    logger.info(" Total in store   : %s", final_count)
    logger.info("═══════════════════════════════════════════════")


if __name__ == "__main__":
    main()
