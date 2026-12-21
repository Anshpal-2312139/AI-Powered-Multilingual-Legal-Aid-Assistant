"""Tests for lightweight cloud-free mode: TfidfRetriever + Gemini/Groq routing."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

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


def _make_response(status_code: int, payload: dict) -> httpx.Response:
    return httpx.Response(status_code=status_code, json=payload)


def test_gemini_falls_back_on_503_without_persisting_override():
    called_urls: list[str] = []
    captured_headers: list[dict] = []

    def fake_post(url, headers=None, json=None):
        called_urls.append(url)
        captured_headers.append(headers or {})
        if len(called_urls) == 1:
            return _make_response(503, {"error": {"message": "high demand"}})
        return _make_response(200, {"candidates": [{"content": {"parts": [{"text": "fallback-answer"}]}}]})

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = fake_post

    with patch.object(llm_service, "GEMINI_API_KEY", "test-fake-key"), \
         patch.object(llm_service, "GEMINI_MODEL", "gemini-3.6-flash"), \
         patch.object(llm_service, "_resolved_gemini_model", None), \
         patch.object(llm_service, "_transient_gemini_fallback", None), \
         patch.object(llm_service.httpx, "Client", return_value=mock_client):
        result = llm_service._call_gemini_chat([{"role": "user", "content": "What is Article 21?"}])
        assert result == "fallback-answer"
        assert len(called_urls) == 2
        assert "gemini-3.6-flash" in called_urls[0]
        assert "gemini-3.5-flash-lite" in called_urls[1]
        assert all("?key=" not in u for u in called_urls)
        assert all(h.get("x-goog-api-key") == "test-fake-key" for h in captured_headers)
        assert llm_service._resolved_gemini_model is None
        assert llm_service._transient_gemini_fallback is not None
        assert llm_service._transient_gemini_fallback[0] == "gemini-3.5-flash-lite"

        # Second call inside cooldown goes straight to the healthy fallback model
        assert llm_service._call_gemini_chat([{"role": "user", "content": "Follow-up"}]) == "fallback-answer"
        assert len(called_urls) == 3
        assert "gemini-3.5-flash-lite" in called_urls[2]


def test_gemini_falls_back_on_429():
    responses = [
        _make_response(429, {"error": {"message": "rate limit"}}),
        _make_response(200, {"candidates": [{"content": {"parts": [{"text": "ok-after-429"}]}}]}),
    ]
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = responses

    with patch.object(llm_service, "GEMINI_API_KEY", "test-fake-key"), \
         patch.object(llm_service, "GEMINI_MODEL", "gemini-3.6-flash"), \
         patch.object(llm_service, "_resolved_gemini_model", None), \
         patch.object(llm_service, "_transient_gemini_fallback", None), \
         patch.object(llm_service.httpx, "Client", return_value=mock_client):
        assert llm_service._call_gemini_chat([{"role": "user", "content": "hi"}]) == "ok-after-429"
        assert mock_client.post.call_count == 2


def test_gemini_does_not_fallback_on_403_and_redacts_key():
    fake_secret = "FAKE_SECRET_TOKEN_XYZ"
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = _make_response(403, {"error": {"message": f"denied for {fake_secret}"}})

    with patch.object(llm_service, "GEMINI_API_KEY", fake_secret), \
         patch.object(llm_service, "GEMINI_MODEL", "gemini-3.6-flash"), \
         patch.object(llm_service, "_resolved_gemini_model", None), \
         patch.object(llm_service, "_transient_gemini_fallback", None), \
         patch.object(llm_service.httpx, "Client", return_value=mock_client):
        with pytest.raises(llm_service.LLMServiceError) as exc_info:
            llm_service._call_gemini_chat([{"role": "user", "content": "hi"}])
        assert mock_client.post.call_count == 1
        assert fake_secret not in str(exc_info.value)
        assert "[REDACTED]" in str(exc_info.value)


def test_gemini_falls_back_on_timeout():
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = [
        httpx.ReadTimeout("timed out"),
        _make_response(200, {"candidates": [{"content": {"parts": [{"text": "ok-after-timeout"}]}}]}),
    ]

    with patch.object(llm_service, "GEMINI_API_KEY", "test-fake-key"), \
         patch.object(llm_service, "GEMINI_MODEL", "gemini-3.6-flash"), \
         patch.object(llm_service, "_resolved_gemini_model", None), \
         patch.object(llm_service, "_transient_gemini_fallback", None), \
         patch.object(llm_service.httpx, "Client", return_value=mock_client):
        assert llm_service._call_gemini_chat([{"role": "user", "content": "hi"}]) == "ok-after-timeout"
        assert mock_client.post.call_count == 2
        assert llm_service._resolved_gemini_model is None
