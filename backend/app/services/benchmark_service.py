"""
app.services.benchmark_service
──────────────────────────────
Runs reproducible Legal RAG Benchmarking comparing:
  1. Baseline retrieval (raw retriever top_k)
  2. Iterative Retrieval Correction (threshold filtering + deduplication + bounded retry)

Persists the latest JSON report to backend/data/benchmarks/latest_report.json.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import DATA_DIR, RETRIEVAL_RELEVANCE_THRESHOLD
from app.services.retrieval.base import BaseRetriever, RetrievalResult
from app.services.retrieval.corrective import retrieve_with_correction
from app.services.retrieval.factory import get_retriever

logger = logging.getLogger(__name__)

BENCHMARK_DIR: Path = DATA_DIR / "benchmarks"
DATASET_PATH: Path = BENCHMARK_DIR / "legal_rag_benchmark.json"
LATEST_REPORT_PATH: Path = BENCHMARK_DIR / "latest_report.json"


def _is_relevant(result: RetrievalResult, expected_terms: List[str]) -> bool:
    if not expected_terms:
        return False
    haystack = f"{result.section} {result.chapter} {result.text}".lower()
    return any(term.lower() in haystack for term in expected_terms)


def _score_results(results: List[RetrievalResult], expected_terms: List[str], k: int) -> Dict[str, Any]:
    if not results:
        return {"hit": False, "precision": 0.0, "rr": 0.0, "first_rank": None, "top_score": 0.0}
    top = results[:k]
    relevant_flags = [_is_relevant(r, expected_terms) for r in top]
    hit = any(relevant_flags)
    precision = sum(relevant_flags) / len(top) if top else 0.0
    first_rank = next((i + 1 for i, ok in enumerate(relevant_flags) if ok), None)
    rr = (1.0 / first_rank) if first_rank else 0.0
    return {
        "hit": hit,
        "precision": round(precision, 4),
        "rr": round(rr, 4),
        "first_rank": first_rank,
        "top_score": round(top[0].score, 4),
    }


def _aggregate_metrics(rows: List[Dict[str, Any]], key: str) -> Dict[str, Any]:
    in_scope = [r for r in rows if r["in_scope"]]
    neg_controls = [r for r in rows if not r["in_scope"]]

    n_in = len(in_scope)
    n_neg = len(neg_controls)

    hit_at_k = sum(1 for r in in_scope if r[key]["hit"]) / n_in if n_in else 0.0
    precision_at_k = sum(r[key]["precision"] for r in in_scope) / n_in if n_in else 0.0
    mrr = sum(r[key]["rr"] for r in in_scope) / n_in if n_in else 0.0
    avg_latency_ms = sum(r[key]["latency_ms"] for r in rows) / len(rows) if rows else 0.0
    avg_chunks = sum(r[key]["returned_count"] for r in rows) / len(rows) if rows else 0.0
    rejection_rate = (
        sum(1 for r in neg_controls if not r[key]["sufficient_evidence"]) / n_neg if n_neg else 1.0
    )

    return {
        "hit_at_k": round(hit_at_k, 4),
        "precision_at_k": round(precision_at_k, 4),
        "mrr": round(mrr, 4),
        "negative_rejection_rate": round(rejection_rate, 4),
        "avg_latency_ms": round(avg_latency_ms, 1),
        "avg_returned_chunks": round(avg_chunks, 2),
    }


def load_benchmark_dataset(dataset_path: Path = DATASET_PATH) -> Dict[str, Any]:
    if not dataset_path.exists():
        raise FileNotFoundError(f"Benchmark dataset not found at {dataset_path}")
    return json.loads(dataset_path.read_text(encoding="utf-8"))


def load_latest_report(report_path: Path = LATEST_REPORT_PATH) -> Optional[Dict[str, Any]]:
    if not report_path.exists():
        return None
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Failed to read latest benchmark report: %s", e)
        return None


def run_benchmark(
    backend: str = "chroma",
    top_k: int = 3,
    threshold: float = RETRIEVAL_RELEVANCE_THRESHOLD,
    retriever: Optional[BaseRetriever] = None,
    save_report: bool = True,
) -> Dict[str, Any]:
    """Run the benchmark dataset comparing baseline vs iterative correction."""
    dataset = load_benchmark_dataset()
    cases = dataset.get("cases", [])

    if retriever is None:
        retriever = get_retriever(prefer=backend)

    if retriever is None or not retriever.is_available():
        raise RuntimeError(f"Retriever backend '{backend}' is unavailable or corpus is empty.")

    rows: List[Dict[str, Any]] = []
    for case in cases:
        query = case["question"]
        expected_terms = case.get("expected_terms", [])
        in_scope = bool(case.get("in_scope", True))

        # 1. Baseline raw retrieval
        t0 = time.perf_counter()
        raw_results = retriever.search(query, top_k=top_k)
        base_ms = (time.perf_counter() - t0) * 1000.0
        base_score = _score_results(raw_results, expected_terms, top_k)

        # 2. Iterative Retrieval Correction
        t1 = time.perf_counter()
        corr_report = retrieve_with_correction(
            query,
            retriever=retriever,
            top_k=top_k,
            threshold=threshold,
        )
        corr_ms = (time.perf_counter() - t1) * 1000.0
        corr_score = _score_results(corr_report.results, expected_terms, top_k)

        rows.append(
            {
                "id": case["id"],
                "category": case.get("category", "General"),
                "question": query,
                "in_scope": in_scope,
                "expected_section": case.get("expected_section"),
                "baseline": {
                    **base_score,
                    "returned_count": len(raw_results),
                    "sufficient_evidence": len(raw_results) > 0,
                    "latency_ms": round(base_ms, 1),
                    "top_sections": [r.section or r.source_id for r in raw_results[:top_k]],
                },
                "corrective": {
                    **corr_score,
                    "returned_count": len(corr_report.results),
                    "sufficient_evidence": corr_report.sufficient_evidence,
                    "attempts": corr_report.attempts,
                    "filtered_out_count": corr_report.filtered_out_count,
                    "latency_ms": round(corr_ms, 1),
                    "top_sections": [r.section or r.source_id for r in corr_report.results[:top_k]],
                },
            }
        )

    actual_backend = (
        rows[0]["corrective"]["top_sections"] and retriever.__class__.__name__
    )
    if rows and rows[0]["baseline"]["returned_count"] > 0:
        sample = retriever.search(cases[0]["question"], top_k=1)
        if sample:
            actual_backend = sample[0].retriever

    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": dataset.get("version", "1.0"),
        "backend": str(actual_backend),
        "top_k": top_k,
        "relevance_threshold": threshold,
        "total_cases": len(cases),
        "in_scope_cases": sum(1 for c in cases if c.get("in_scope", True)),
        "negative_control_cases": sum(1 for c in cases if not c.get("in_scope", True)),
        "summary": {
            "baseline": _aggregate_metrics(rows, "baseline"),
            "corrective": _aggregate_metrics(rows, "corrective"),
        },
        "cases": rows,
    }

    if save_report:
        BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
        LATEST_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
