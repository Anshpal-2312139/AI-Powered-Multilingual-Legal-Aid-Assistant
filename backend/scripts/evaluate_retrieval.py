"""
scripts/evaluate_retrieval.py — Retrieval Evaluation Script
═════════════════════════════════════════════════════════════

Runs a set of known legal queries against the live ChromaDB corpus
and evaluates whether semantically relevant chunks are returned.

Usage
─────
  cd legal-aid-assistant/
  python -m scripts.evaluate_retrieval               # default: chroma
  python -m scripts.evaluate_retrieval --backend numpy
  python -m scripts.evaluate_retrieval --top-k 3
  python -m scripts.evaluate_retrieval --verbose

Output
──────
  For each query, prints top-k results with:
    • rank, score, retriever tag
    • section, chapter, source_id
    • snippet of chunk text (first 120 chars)
    • RELEVANT / NOT_RELEVANT / UNKNOWN assessment

  Final summary: pass/fail counts and overall pass rate.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

# ── Path setup ────────────────────────────────────────────────────────────────
_BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BACKEND_DIR))

from app.services.retrieval import get_retriever, RetrievalResult  # noqa: E402

logging.basicConfig(
    level=logging.WARNING,   # suppress embedder download noise during eval
    format="%(levelname)s %(message)s",
)
logger = logging.getLogger("evaluate")

# ══════════════════════════════════════════════════════════════════════════════
# Evaluation queries
# Each query has:
#   query          : the natural language search string
#   expected_terms : ANY of these must appear in section/chapter/text of top result
#   description    : human-readable test name
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class EvalQuery:
    description:    str
    query:          str
    expected_terms: List[str]   # case-insensitive match in top result
    min_score:      float = 0.3  # top result must score at least this


EVAL_QUERIES: List[EvalQuery] = [
    EvalQuery(
        description    = "Right to life and personal liberty",
        query          = "right to life personal liberty protection",
        expected_terms = ["21", "life", "liberty", "personal"],
        min_score      = 0.3,
    ),
    EvalQuery(
        description    = "Equality before law",
        query          = "equality before law equal protection",
        expected_terms = ["14", "equality", "equal", "protection"],
        min_score      = 0.3,
    ),
    EvalQuery(
        description    = "Preamble — sovereign democratic republic",
        query          = "sovereign socialist secular democratic republic India",
        expected_terms = ["preamble", "sovereign", "democratic", "republic", "india"],
        min_score      = 0.2,
    ),
    EvalQuery(
        description    = "Murder punishment",
        query          = "punishment for murder imprisonment death penalty",
        expected_terms = ["murder", "death", "imprisonment", "302", "punishment"],
        min_score      = 0.2,
    ),
    EvalQuery(
        description    = "Cheating / fraud offence",
        query          = "cheating fraud dishonest inducement property",
        expected_terms = ["cheat", "fraud", "dishonest", "420", "property"],
        min_score      = 0.2,
    ),
    EvalQuery(
        description    = "Directive Principles of State Policy",
        query          = "directive principles state policy welfare",
        expected_terms = ["directive", "state policy", "dpsp", "welfare"],
        min_score      = 0.1,   # may not be in synthetic corpus
    ),
    EvalQuery(
        description    = "Freedom of speech",
        query          = "freedom of speech expression right to speak",
        expected_terms = ["19", "speech", "expression", "freedom"],
        min_score      = 0.1,
    ),
]


# ══════════════════════════════════════════════════════════════════════════════
# Evaluation logic
# ══════════════════════════════════════════════════════════════════════════════

def _result_is_relevant(result: RetrievalResult, terms: List[str]) -> bool:
    """Check if any expected term appears in section, chapter, or text (case-insensitive)."""
    haystack = (
        result.section.lower() + " " +
        result.chapter.lower() + " " +
        result.text.lower()
    )
    return any(t.lower() in haystack for t in terms)


def _evaluate_query(
    retriever,
    eq: EvalQuery,
    top_k: int,
    verbose: bool,
) -> tuple[bool, float, Optional[RetrievalResult]]:
    """
    Run one query. Returns (passed, top_score, top_result).
    passed = True if top result is relevant AND score >= min_score.
    """
    results = retriever.search(eq.query, top_k=top_k)

    if not results:
        if verbose:
            print(f"  ⚠ No results returned")
        return False, 0.0, None

    top = results[0]
    is_relevant = _result_is_relevant(top, eq.expected_terms)
    passed = is_relevant and top.score >= eq.min_score

    if verbose:
        for res in results:
            relevant_marker = "✓ RELEVANT" if _result_is_relevant(res, eq.expected_terms) else "✗"
            print(
                f"  [{res.rank}] score={res.score:.3f} | {res.source_id} | "
                f"{res.section[:40]:<40} | {relevant_marker}"
            )
            print(f"      {res.text[:120].strip()}")

    return passed, top.score, top


def run_evaluation(backend: str, top_k: int, verbose: bool) -> None:
    print("=" * 65)
    print(f"  Retrieval Evaluation — backend={backend}  top_k={top_k}")
    print("=" * 65)

    # Build retriever
    print(f"\nInitialising retriever (loading embedding model)…")
    t0 = time.perf_counter()
    retriever = get_retriever(prefer=backend)
    elapsed_init = time.perf_counter() - t0

    if retriever is None:
        print("\n✗ No retriever available. Run the ingestion pipeline first:")
        print("  python backend/scripts/ingest_corpus.py --reset")
        sys.exit(1)

    print(f"  Retriever : {retriever.__class__.__name__}")
    print(f"  Available : {retriever.is_available()}")
    print(f"  Init time : {elapsed_init:.1f}s")

    # Run queries
    passed_count = 0
    results_summary = []

    print(f"\n{'─'*65}")
    for eq in EVAL_QUERIES:
        print(f"\nQuery: \"{eq.query}\"")
        print(f"Test : {eq.description}")
        print(f"Expects any of: {eq.expected_terms}")

        t1 = time.perf_counter()
        passed, top_score, top_result = _evaluate_query(
            retriever, eq, top_k=top_k, verbose=verbose
        )
        elapsed_q = time.perf_counter() - t1

        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  → {status}  top_score={top_score:.3f}  latency={elapsed_q*1000:.0f}ms")
        if top_result and not verbose:
            print(f"  → Top: {top_result.section} | {top_result.source_id}")

        if passed:
            passed_count += 1
        results_summary.append((eq.description, passed, top_score))

    # Summary
    total = len(EVAL_QUERIES)
    pass_rate = passed_count / total * 100
    print(f"\n{'═'*65}")
    print(f"  Results: {passed_count}/{total} passed  ({pass_rate:.0f}% pass rate)")
    print(f"{'=' * 65}")

    print(f"\n{'Query':<45} {'Score':>6}  {'Status'}")
    print(f"{'─'*65}")
    for desc, ok, score in results_summary:
        status = "PASS ✓" if ok else "FAIL ✗"
        print(f"  {desc[:43]:<43} {score:>6.3f}  {status}")

    # Corpus note
    print(f"\nNote: Synthetic corpus has 10 chunks (development data).")
    print(f"      Queries about real Acts may score low until real files are ingested.")
    print(f"      Run: python backend/scripts/ingest_corpus.py --reset  (after adding files)")


# ══════════════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval quality")
    parser.add_argument("--backend", default="chroma",
                        choices=["chroma", "numpy"],
                        help="Retriever backend to evaluate")
    parser.add_argument("--top-k", type=int, default=5,
                        help="Number of results per query")
    parser.add_argument("--verbose", action="store_true",
                        help="Print all top-k results, not just the top")
    args = parser.parse_args()

    run_evaluation(
        backend=args.backend,
        top_k=args.top_k,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
