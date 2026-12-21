"""
app/services/llm_service.py — Phase 5
─────────────────────────────────────────
Handles all communication with the local Ollama LLM.
Enforces strict JSON structured outputs and implements a retry/repair loop.
"""

import json
import logging
import time
from typing import Type, TypeVar, Any, Optional

import httpx
from pydantic import BaseModel, ValidationError

from app.config import (
    OLLAMA_BASE_URL,
    LLM_MODEL,
    LLM_RETRY_ATTEMPTS,
    LLM_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GROQ_API_KEY,
    GROQ_MODEL,
)

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMServiceError(Exception):
    """Raised when the LLM repeatedly fails to return valid JSON."""
    pass


def _call_ollama(
    prompt: str,
    system: str = "",
    require_json: bool = True,
    json_schema: Optional[dict[str, Any]] = None,
) -> str:
    """Make a synchronous HTTP call to the local Ollama instance."""
    url = f"{OLLAMA_BASE_URL.rstrip('/')}/api/generate"
    payload = {
        "model": LLM_MODEL,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {
            "temperature": 0.1 if require_json else 0.7,
        }
    }
    if require_json:
        # Use native JSON Schema structured decoding when available so small
        # local models cannot echo schema metadata or emit wrong field types.
        payload["format"] = json_schema if json_schema is not None else "json"
        
    logger.debug("Calling Ollama URL: %s with model %s", url, LLM_MODEL)
    try:
        with httpx.Client(timeout=180.0) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return data.get("response", "")
    except httpx.HTTPError as e:
        logger.error("Ollama HTTP Error: %s", e)
        raise LLMServiceError(f"Failed to communicate with local Ollama: {e}")


def _call_ollama_chat(messages: list[dict[str, str]], system: str = "") -> str:
    """Make a synchronous multi-turn chat request to the local Ollama /api/chat endpoint."""
    url = f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    chat_messages: list[dict[str, str]] = []
    if system:
        chat_messages.append({"role": "system", "content": system})
    chat_messages.extend(messages)

    payload = {
        "model": LLM_MODEL,
        "messages": chat_messages,
        "stream": False,
        "options": {
            "temperature": 0.6,
        },
    }

    logger.debug("Calling Ollama chat URL: %s with model %s (%d messages)", url, LLM_MODEL, len(chat_messages))
    try:
        with httpx.Client(timeout=180.0) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")
    except httpx.HTTPError as e:
        logger.error("Ollama Chat HTTP Error: %s", e)
        raise LLMServiceError(f"Failed to communicate with local Ollama: {e}")


def _strip_json_fences(text: str) -> str:
    """Remove accidental markdown ```json ... ``` wrappers from LLM output."""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


_resolved_gemini_model: Optional[str] = None
_transient_gemini_fallback: Optional[tuple[str, float]] = None
_TRANSIENT_FALLBACK_TTL_SECONDS = 300.0
_GEMINI_FALLBACK_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-flash-latest",
)
_RETRYABLE_GEMINI_STATUSES: tuple[int, ...] = (404, 429, 503)


def _discover_gemini_models(client: httpx.Client, headers: dict[str, str]) -> list[str]:
    """Query the Gemini models endpoint once to list active generateContent models in priority order."""
    try:
        resp = client.get("https://generativelanguage.googleapis.com/v1beta/models", headers=headers)
        resp.raise_for_status()
        models = resp.json().get("models") or []
        supported = [
            m["name"].removeprefix("models/")
            for m in models
            if "generateContent" in (m.get("supportedGenerationMethods") or [])
            and m.get("name")
        ]
        # Prefer lightweight/fast text flash models first, excluding media/embedding variants
        excluded_tokens = ("image", "tts", "audio", "embedding", "live", "veo", "imagen", "robotics", "computer-use")
        text_models = [
            name for name in supported
            if not any(tok in name.lower() for tok in excluded_tokens)
        ]
        flash_models = [name for name in text_models if "flash" in name.lower()]
        preferred_order = (
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-3.5-flash-lite",
            "gemini-3.6-flash",
            "gemini-3.8-flash",
            "gemini-flash-latest",
            "gemini-flash-lite-latest",
        )
        ordered: list[str] = []
        for pref in preferred_order:
            if pref in flash_models and pref not in ordered:
                ordered.append(pref)
        for name in sorted(flash_models, reverse=True):
            if name not in ordered:
                ordered.append(name)
        for name in sorted(text_models, reverse=True):
            if name not in ordered:
                ordered.append(name)
        return ordered
    except Exception as exc:
        logger.warning("Gemini model discovery failed: %s", type(exc).__name__)
        return []


def _discover_gemini_model(client: httpx.Client, headers: dict[str, str]) -> Optional[str]:
    """Return the highest-priority active Gemini model, if discoverable."""
    models = _discover_gemini_models(client, headers)
    return models[0] if models else None


def _call_gemini_chat(
    messages: list[dict[str, str]],
    system: str = "",
    require_json: bool = False,
) -> str:
    """Call Google Gemini REST API using header auth (never logs API keys in URLs)."""
    global _resolved_gemini_model, _transient_gemini_fallback

    api_key = GEMINI_API_KEY.strip()
    if not api_key:
        raise LLMServiceError("GEMINI_API_KEY is not configured. Set it in your environment variables.")

    contents = [
        {
            "role": "model" if m["role"] == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        }
        for m in messages
    ]
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {
            "temperature": 0.1 if require_json else 0.6,
        },
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if require_json:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    configured_model = _resolved_gemini_model or GEMINI_MODEL.strip() or "gemini-3.6-flash"
    if _transient_gemini_fallback and time.monotonic() < _transient_gemini_fallback[1]:
        primary_model = _transient_gemini_fallback[0]
    else:
        _transient_gemini_fallback = None
        primary_model = configured_model
    model_name = primary_model
    tried_models: set[str] = set()
    candidates_queue: list[str] = [primary_model]
    attempts_summary: list[str] = []
    primary_was_404 = False
    discovered_attempted = False
    response: Optional[httpx.Response] = None
    max_attempts = 6

    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=8.0)) as client:
            while candidates_queue and len(tried_models) < max_attempts:
                model_name = candidates_queue.pop(0)
                if model_name in tried_models:
                    continue
                tried_models.add(model_name)

                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                try:
                    response = client.post(url, headers=headers, json=payload)
                except httpx.TimeoutException as exc:
                    attempts_summary.append(f"{model_name}={type(exc).__name__}")
                    logger.warning("Gemini model '%s' timed out (%s); trying fallback model...", model_name, type(exc).__name__)
                    response = None
                    for fallback in _GEMINI_FALLBACK_MODELS:
                        if fallback not in tried_models and fallback not in candidates_queue:
                            candidates_queue.append(fallback)
                    if not candidates_queue and not discovered_attempted:
                        discovered_attempted = True
                        for m in _discover_gemini_models(client, headers):
                            if m not in tried_models and m not in candidates_queue:
                                candidates_queue.append(m)
                    continue

                if response.is_success:
                    # Persist fallback permanently only when the configured model is deprecated (404).
                    # For transient 429/503/timeout spikes, pin the working fallback briefly (5 min)
                    # so multi-pass analysis and follow-up turns stay fast without retrying a hung model.
                    if primary_was_404 and model_name != primary_model:
                        _resolved_gemini_model = model_name
                        _transient_gemini_fallback = None
                        logger.info("Switched to active Gemini model: %s", model_name)
                    elif model_name != primary_model:
                        _transient_gemini_fallback = (model_name, time.monotonic() + _TRANSIENT_FALLBACK_TTL_SECONDS)
                        logger.info(
                            "Served Gemini request via temporary fallback model: %s (cooldown %ds)",
                            model_name,
                            int(_TRANSIENT_FALLBACK_TTL_SECONDS),
                        )
                    break

                attempts_summary.append(f"{model_name}={response.status_code}")

                if response.status_code not in _RETRYABLE_GEMINI_STATUSES:
                    break

                if response.status_code == 404:
                    if model_name == primary_model:
                        primary_was_404 = True
                    if not discovered_attempted:
                        discovered_attempted = True
                        logger.warning("Gemini model '%s' returned 404; discovering active models...", model_name)
                        discovered_list = _discover_gemini_models(client, headers)
                        for m in reversed(discovered_list):
                            if m not in tried_models and m not in candidates_queue:
                                candidates_queue.insert(0, m)
                else:
                    logger.warning(
                        "Gemini model '%s' returned HTTP %s; trying fallback model...",
                        model_name,
                        response.status_code,
                    )

                for fallback in _GEMINI_FALLBACK_MODELS:
                    if fallback not in tried_models and fallback not in candidates_queue:
                        candidates_queue.append(fallback)

                if not candidates_queue and not discovered_attempted:
                    discovered_attempted = True
                    for m in _discover_gemini_models(client, headers):
                        if m not in tried_models and m not in candidates_queue:
                            candidates_queue.append(m)

            if response is None:
                summary = ", ".join(attempts_summary) or "all candidate models timed out"
                raise LLMServiceError(f"Failed to communicate with Gemini API: {summary}")
            if not response.is_success:
                err_msg = response.text[:300].replace(api_key, "[REDACTED]")
                logger.error("Gemini HTTP %s (attempts=%s): %s", response.status_code, ", ".join(attempts_summary), err_msg)
                reason = ""
                try:
                    reason = (response.json().get("error") or {}).get("message", "")[:160].replace(api_key, "[REDACTED]")
                except Exception:
                    pass
                detail = f" ({reason})" if reason else ""
                summary = f" [tried: {', '.join(attempts_summary)}]" if len(attempts_summary) > 1 else ""
                raise LLMServiceError(f"Gemini API HTTP {response.status_code} for model {model_name}{detail}{summary}")

            data = response.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMServiceError("Gemini returned no candidates.")
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts)
            return _strip_json_fences(text) if require_json else text
    except LLMServiceError:
        raise
    except httpx.HTTPError as e:
        logger.error("Gemini network error (model=%s): %s", model_name, type(e).__name__)
        raise LLMServiceError(f"Failed to communicate with Gemini API: {type(e).__name__}")


def _call_groq_chat(
    messages: list[dict[str, str]],
    system: str = "",
    require_json: bool = False,
) -> str:
    """Call Groq OpenAI-compatible REST API (free tier compatible, zero SDK needed)."""
    if not GROQ_API_KEY:
        raise LLMServiceError("GROQ_API_KEY is not configured. Set it in your environment variables.")

    url = "https://api.groq.com/openai/v1/chat/completions"
    chat_messages: list[dict[str, str]] = []
    if system:
        chat_messages.append({"role": "system", "content": system})
    chat_messages.extend(messages)

    payload: dict[str, Any] = {
        "model": GROQ_MODEL,
        "messages": chat_messages,
        "temperature": 0.1 if require_json else 0.6,
    }
    if require_json:
        payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=90.0) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"]
            return _strip_json_fences(text) if require_json else text
    except (httpx.HTTPError, KeyError, IndexError) as e:
        logger.error("Groq HTTP Error: %s", e)
        raise LLMServiceError(f"Failed to communicate with Groq API: {e}")


def call_llm(
    prompt: str,
    system: str = "",
    require_json: bool = True,
    json_schema: Optional[dict[str, Any]] = None,
) -> str:
    """Dispatch single-turn generation to the configured LLM provider."""
    provider = LLM_PROVIDER.lower()
    if provider == "gemini":
        return _call_gemini_chat([{"role": "user", "content": prompt}], system=system, require_json=require_json)
    if provider == "groq":
        return _call_groq_chat([{"role": "user", "content": prompt}], system=system, require_json=require_json)
    return _call_ollama(prompt, system=system, require_json=require_json, json_schema=json_schema)


def call_llm_chat(messages: list[dict[str, str]], system: str = "") -> str:
    """Dispatch multi-turn chat to the configured LLM provider."""
    provider = LLM_PROVIDER.lower()
    if provider == "gemini":
        return _call_gemini_chat(messages, system=system, require_json=False)
    if provider == "groq":
        return _call_groq_chat(messages, system=system, require_json=False)
    return _call_ollama_chat(messages, system=system)


def generate_structured(
    prompt: str,
    response_model: Type[T],
    system_prompt: str = "You are a legal AI assistant. Output ONLY valid JSON."
) -> T:
    """
    Prompt the LLM to generate structured JSON matching the provided Pydantic model.
    Implements a controlled retry loop if the LLM hallucinates or returns invalid JSON.
    """
    raw_schema = response_model.model_json_schema()
    schema = json.dumps(raw_schema, indent=2)
    
    # Instruct the LLM on exactly what JSON structure is required
    full_prompt = (
        f"{prompt}\n\n"
        f"CRITICAL INSTRUCTION: You MUST return a JSON data object that strictly conforms "
        f"to the following JSON Schema. Output actual values directly for every field — "
        f"do NOT copy schema wrapper keys like 'title', 'type', 'properties', or 'description', "
        f"and do NOT use null for non-nullable fields. Do not add any conversational text "
        f"before or after.\n"
        f"Schema:\n{schema}"
    )

    last_error = ""
    for attempt in range(1 + LLM_RETRY_ATTEMPTS):
        if attempt > 0:
            logger.warning("LLM Retry Attempt %d/%d for model %s", attempt, LLM_RETRY_ATTEMPTS, response_model.__name__)
            repair_prompt = (
                f"{full_prompt}\n\n"
                f"Your previous attempt failed with this error:\n{last_error}\n"
                f"Please fix the JSON and try again."
            )
            current_prompt = repair_prompt
        else:
            current_prompt = full_prompt

        raw_response = (
            _call_ollama(current_prompt, system_prompt, json_schema=raw_schema)
            if LLM_PROVIDER.lower() == "ollama"
            else call_llm(current_prompt, system=system_prompt, require_json=True, json_schema=raw_schema)
        )
        
        try:
            # 1. Parse JSON
            parsed_json = json.loads(_strip_json_fences(raw_response))
            
            # 2. Validate with Pydantic
            validated_obj = response_model.model_validate(parsed_json)
            return validated_obj
            
        except json.JSONDecodeError as e:
            last_error = f"Invalid JSON format: {e}. Raw response: {raw_response[:200]}..."
            logger.debug("JSON Decode Error: %s", last_error)
            
        except ValidationError as e:
            last_error = f"JSON did not match required schema: {e.json()}"
            logger.debug("Pydantic Validation Error: %s", last_error)
            
    # If we exhaust retries
    raise LLMServiceError(
        f"LLM failed to produce valid {response_model.__name__} "
        f"after {1 + LLM_RETRY_ATTEMPTS} attempts. Last error: {last_error}"
    )
