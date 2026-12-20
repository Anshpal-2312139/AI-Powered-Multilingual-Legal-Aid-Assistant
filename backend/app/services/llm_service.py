"""
app/services/llm_service.py — Phase 5
─────────────────────────────────────────
Handles all communication with the local Ollama LLM.
Enforces strict JSON structured outputs and implements a retry/repair loop.
"""

import json
import logging
from typing import Type, TypeVar, Any, Optional

import httpx
from pydantic import BaseModel, ValidationError

from app.config import OLLAMA_BASE_URL, LLM_MODEL, LLM_RETRY_ATTEMPTS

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

        raw_response = _call_ollama(current_prompt, system_prompt, json_schema=raw_schema)
        
        try:
            # 1. Parse JSON
            parsed_json = json.loads(raw_response)
            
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
