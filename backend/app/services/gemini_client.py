"""
gemini_client.py - Shared resilient Google GenAI client for vision, chat, and advisory.
No fabricated/canned text responses: retries across live configured Gemini models on
transient 404/429/503 responses and raises GeminiUnavailableError when unreachable.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from google import genai
from google.genai import types

import app.config as cfg

logger = logging.getLogger("biochar.gemini")

LIVE_GEMINI_FALLBACKS: tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)


class GeminiUnavailableError(RuntimeError):
    """Raised when no configured Gemini model can complete the request."""


def build_candidate_models(preferred: Optional[str] = None) -> list[str]:
    primary = (preferred or cfg.GEMINI_MODEL or "gemini-3.8-flash").strip()
    seen: set[str] = set()
    ordered: list[str] = []
    for m in [primary, *LIVE_GEMINI_FALLBACKS]:
        if m and m not in seen:
            seen.add(m)
            ordered.append(m)
    return ordered


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    if any(tok in msg for tok in ("api_key_invalid", "invalid api key", "permission_denied", "401", "403")):
        return False
    return any(
        tok in msg
        for tok in ("503", "unavailable", "404", "not_found", "not found", "429", "resource_exhausted", "overloaded")
    )


def generate_gemini_content(
    contents: Any,
    *,
    temperature: float = 0.25,
    system_instruction: Optional[str] = None,
    response_mime_type: Optional[str] = None,
    timeout_ms: int = 25000,
    preferred_model: Optional[str] = None,
) -> tuple[str, str]:
    """
    Call Google GenAI across the live Gemini model chain.
    Returns (response_text, model_used). Raises GeminiUnavailableError on failure.
    """
    api_key = (cfg.GEMINI_API_KEY or "").strip()
    if not api_key:
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured on the backend.")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )

    config_kwargs: dict[str, Any] = {"temperature": temperature}
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction
    if response_mime_type:
        config_kwargs["response_mime_type"] = response_mime_type
    gen_config = types.GenerateContentConfig(**config_kwargs)

    candidates = build_candidate_models(preferred_model)
    last_exc: Optional[Exception] = None

    for model_name in candidates:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=gen_config,
            )
            text = (getattr(response, "text", None) or "").strip()
            if text:
                if model_name != candidates[0]:
                    logger.info("Gemini fallback succeeded on %s (primary %s unavailable)", model_name, candidates[0])
                return text, model_name
        except Exception as exc:
            last_exc = exc
            logger.warning("Gemini model %s failed: %s", model_name, exc)
            if not _is_retryable_error(exc):
                break

    raise GeminiUnavailableError(
        f"Live Gemini AI request failed across models ({candidates[0]}): {last_exc}"
    )


def extract_json_object(raw_text: str) -> Optional[dict[str, Any]]:
    """Parse JSON object cleanly even if wrapped in markdown code fences."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
