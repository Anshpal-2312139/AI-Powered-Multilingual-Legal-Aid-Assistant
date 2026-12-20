"""
Tests for the three added features:
  1. Iterative Retrieval Correction
  2. Legal RAG Benchmarking
  3. Explainable Legal Risk Analysis (schema + service integration)
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.schemas.analysis import (  # noqa: E402
    DocumentAnalysisResponse,
    RiskFlag,
)
from app.services.benchmark_service import run_benchmark  # noqa: E402
from app.services.retrieval.base import BaseRetriever, RetrievalResult  # noqa: E402
from app.services.retrieval.corrective import (  # noqa: E402
    refine_query,
    retrieve_with_correction,
)


def _make_result(chunk_id: str, text: str, score: float, section: str = "Article 21", rank: int = 1) -> RetrievalResult:
    return RetrievalResult(
        chunk_id=chunk_id,
        text=text,
        source_id="synthetic_dev_v1",
        section=section,
        chapter="Part III",
        authority="Test",
        jurisdiction="India",
        version="v1",
        doc_type="synthetic",
        score=score,
        retriever="mock",
        rank=rank,
    )


class ScriptedRetriever(BaseRetriever):
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def is_available(self) -> bool:
        return True

    def search(self, query: str, top_k: int = 5, source_filter=None):
        self.calls.append((query, top_k))
        if not self.responses:
            return []
        return self.responses.pop(0)[:top_k]


def test_corrective_retains_relevant_and_filters_irrelevant_and_redundant():
    r = ScriptedRetriever([
        [
            _make_result("c1", "Protection of life and personal liberty under Article 21.", 0.82),
            _make_result("c2", "Protection of life and personal liberty under Article 21.", 0.80),  # duplicate text
            _make_result("c3", "Unrelated cooking recipe for dosa batter.", 0.12, section="Other"),
        ]
    ])
    report = retrieve_with_correction("right to life", retriever=r, top_k=3, threshold=0.35, min_relevant=1)
    assert report.attempts == 1
    assert report.sufficient_evidence is True
    assert [x.chunk_id for x in report.results] == ["c1"]
    assert report.results[0].section == "Article 21"
    assert report.filtered_out_count == 2


def test_corrective_triggers_single_retry_and_respects_cap():
    r = ScriptedRetriever([
        [_make_result("low1", "Weak match.", 0.18)],
        [_make_result("good1", "Article 14 equality before law and equal protection.", 0.72, section="Article 14")],
        [_make_result("never", "Should never be queried.", 0.99)],
    ])
    report = retrieve_with_correction(
        "What about equality?",
        retriever=r,
        top_k=3,
        threshold=0.35,
        min_relevant=1,
        max_corrections=1,
    )
    assert report.attempts == 2
    assert len(r.calls) == 2
    assert report.refined_query is not None
    assert report.sufficient_evidence is True
    assert [x.chunk_id for x in report.results] == ["good1"]


def test_corrective_honest_fallback_when_still_insufficient():
    r = ScriptedRetriever([
        [_make_result("low1", "Irrelevant text about masala dosa.", 0.10)],
        [_make_result("low2", "Irrelevant text about kitchen spices.", 0.15)],
    ])
    report = retrieve_with_correction(
        "best masala dosa recipe",
        retriever=r,
        top_k=3,
        threshold=0.35,
        min_relevant=1,
        max_corrections=1,
    )
    assert report.attempts == 2
    assert report.sufficient_evidence is False
    assert report.results == []


def test_refine_query_adds_legal_hints():
    refined = refine_query("What should I do about online fraud?")
    assert "cheating" in refined.lower()
    assert "what" not in refined.lower().split()


def test_benchmark_runner_metrics_and_negative_controls():
    class FakeLegalRetriever(BaseRetriever):
        def is_available(self) -> bool:
            return True

        def search(self, query: str, top_k: int = 5, source_filter=None):
            q = query.lower()
            if "dosa" in q or "timing belt" in q:
                return [_make_result("neg", "Unrelated chunk.", 0.12, section="Other")]
            if "article 21" in q or "life" in q:
                return [_make_result("a21", "Article 21 protection of life and personal liberty dignity", 0.85, "Article 21")]
            if "article 14" in q or "equality" in q:
                return [_make_result("a14", "Article 14 equality before law equal protection discrimination", 0.82, "Article 14")]
            if "speech" in q or "article 19" in q:
                return [_make_result("a19", "Article 19 freedom of speech and reasonable restrictions", 0.79, "Article 19")]
            if "cheating" in q or "415" in q:
                return [_make_result("s415", "Section 415 420 cheating dishonestly", 0.80, "Section 415 — Cheating")]
            if "private defence" in q or "section 100" in q:
                return [_make_result("s100", "Section 100 private defence grievous hurt assault", 0.78, "Section 100")]
            if "information" in q or "rti" in q:
                return [_make_result("rti", "RTI Act right to information thirty days forty-eight hours", 0.84, "Section 3")]
            if "consumer" in q or "defect" in q:
                return [_make_result("cp", "Consumer complaint defect unfair trade practice", 0.76, "Section 2")]
            if "directive principles" in q:
                return [_make_result("dpsp", "Directive Principles Article 37 Article 38 welfare", 0.81, "Part IV — Directive Principles of State Policy")]
            return [_make_result("misc", "General text.", 0.10, "Other")]

    report = run_benchmark(backend="numpy", top_k=3, threshold=0.35, retriever=FakeLegalRetriever(), save_report=False)
    assert report["summary"]["corrective"]["hit_at_k"] == 1.0
    assert report["summary"]["corrective"]["mrr"] == 1.0
    assert report["summary"]["corrective"]["negative_rejection_rate"] == 1.0
    assert report["summary"]["baseline"]["negative_rejection_rate"] == 0.0


def test_risk_flag_and_response_schema_defaults():
    flag = RiskFlag(
        clause_title="Unilateral Termination",
        severity="high",
        category="One-Sided Term",
        explanation="Landlord can terminate without notice.",
        evidence_quote="Landlord may terminate at any time without notice.",
        page_number=2,
        recommended_action="Ask for a mutual 30-day notice clause.",
    )
    assert flag.severity == "high"

    resp = DocumentAnalysisResponse(
        document_id="doc-1",
        analyzed_at="2026-12-20T00:00:00Z",
        document_type="Rental Agreement",
        classification_confidence=0.9,
        short_summary="Short summary.",
        detailed_explanation="Detailed explanation.",
        parties=[],
        important_dates=[],
        amounts=[],
        allegations_or_issues=[],
        obligations=[],
        required_actions=[],
        attention_points=[],
        difficult_terms=[],
    )
    assert resp.risk_analysis == []
    assert resp.overall_risk_level == "none"
    assert resp.retrieval_attempts == 0
    assert resp.filtered_out_chunks == 0
