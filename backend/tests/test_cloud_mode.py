"""Tests for lightweight cloud-free mode: TfidfRetriever + Gemini/Groq routing."""

import sys
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import llm_service  # noqa: E402
from app.services.benchmark_service import run_benchmark  # noqa: E402
from app.services.retrieval.corrective import retrieve_with_correction  # noqa: E402
from app.services.retrieval.tfidf import TfidfRetriever  # noqa: E402


def test_tfidf_retriever_loads_and_matches_article_21():
    retriever = TfidfRetriever()
    assert retriever.is_available()
    results = retriever.search("Article 21 protection of life and personal liberty", top_k=3)
    assert len(results) >= 1
    assert results[0].retriever == "tfidf"
    assert results[0].section == "Article 21"
    assert results[0].score >= 0.25


def test_tfidf_with_corrective_rejects_out_of_scope():
    retriever = TfidfRetriever()
    report = retrieve_with_correction(
        "crispy masala dosa batter recipe at home",
        retriever=retriever,
        top_k=3,
        threshold=0.25,
    )
    assert report.sufficient_evidence is False
    assert report.results == []


def test_tfidf_benchmark_runs_cleanly():
    report = run_benchmark(
        backend="tfidf",
        top_k=3,
        threshold=0.25,
        retriever=TfidfRetriever(),
        save_report=False,
    )
    assert report["backend"] == "tfidf"
    assert report["summary"]["corrective"]["hit_at_k"] >= 0.75
    assert report["summary"]["corrective"]["negative_rejection_rate"] == 1.0


def test_strip_json_fences():
    raw = '```json\n{"ok": true}\n```'
    assert llm_service._strip_json_fences(raw) == '{"ok": true}'


def test_call_llm_routes_to_gemini_and_groq():
    with patch.object(llm_service, "LLM_PROVIDER", "gemini"), \
         patch.object(llm_service, "_call_gemini_chat", return_value="gemini-ok") as mock_g:
        assert llm_service.call_llm("hi", require_json=False) == "gemini-ok"
        assert llm_service.call_llm_chat([{"role": "user", "content": "hi"}]) == "gemini-ok"
        assert mock_g.call_count == 2

    with patch.object(llm_service, "LLM_PROVIDER", "groq"), \
         patch.object(llm_service, "_call_groq_chat", return_value="groq-ok") as mock_q:
        assert llm_service.call_llm("hi", require_json=False) == "groq-ok"
        assert llm_service.call_llm_chat([{"role": "user", "content": "hi"}]) == "groq-ok"
        assert mock_q.call_count == 2
