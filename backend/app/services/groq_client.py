"""
groq_client.py - Resilient Groq Chat Completions client for vision and agronomic advisory.

Handles:
  1. Text advisory generation via Groq fast reasoning/instruct models (`openai/gpt-oss-120b`,
     `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `llama-3.3-70b-versatile`).
  2. Multimodal image+text inspection via Groq vision models (`qwen/qwen3.8-27b`,
     `meta-llama/llama-4-scout-17b-16e-instruct`).
  3. Automatic token/reasoning tuning per model family (`reasoning_effort` & `max_tokens`),
     plus clean fallback across models when rate-limited (429), unavailable (404/503), or
     strict JSON validation fails (400).
No fabricated/canned AI responses: raises GroqUnavailableError cleanly if all fail.
"""
from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any, Optional

import httpx

import app.config as cfg

logger = logging.getLogger("biochar.groq")

LIVE_GROQ_TEXT_FALLBACKS: tuple[str, ...] = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
)

LIVE_GROQ_VISION_FALLBACKS: tuple[str, ...] = (
    "qwen/qwen3.8-27b",
)


class GroqUnavailableError(RuntimeError):
    """Raised when no configured Groq model can complete the request."""


def build_candidate_models(preferred: Optional[str] = None, *, has_images: bool = False) -> list[str]:
    """Return ordered deduplicated Groq model candidates for text or multimodal requests."""
    if has_images:
        default_primary = getattr(cfg, "GROQ_VISION_MODEL", "") or "qwen/qwen3.8-27b"
        fallbacks = LIVE_GROQ_VISION_FALLBACKS
    else:
        default_primary = getattr(cfg, "GROQ_MODEL", "") or "openai/gpt-oss-120b"
        fallbacks = LIVE_GROQ_TEXT_FALLBACKS

    primary = (preferred or default_primary).strip()
    seen: set[str] = set()
    ordered: list[str] = []
    for model_name in [primary, *fallbacks]:
        if model_name and model_name not in seen:
            seen.add(model_name)
            ordered.append(model_name)
    return ordered


def _is_fatal_auth_error(status_code: Optional[int], detail: str) -> bool:
    low = detail.lower()
    if status_code in (401, 403):
        return True
    return any(
        tok in low
        for tok in ("invalid_api_key", "invalid api key", "authentication", "unauthorized")
    )


def _is_network_unreachable(exc: Exception) -> bool:
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        return True
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "getaddrinfo",
            "name or service not known",
            "nodename nor servname",
            "connecterror",
            "connection refused",
        )
    )


def _format_provider_error(model_hint: str, status_code: Optional[int], exc: Optional[Exception]) -> str:
    raw = str(exc or "Unknown Groq API error")
    low = raw.lower()
    if status_code in (401, 403) or "invalid_api_key" in low or "invalid api key" in low:
        return "Groq API rejected GROQ_API_KEY. Verify GROQ_API_KEY in backend environment settings."
    if status_code == 429 or "rate_limit" in low or "429" in low or "quota" in low:
        return f"Groq rate limit reached on {model_hint}. Retry in a few seconds."
    clean = re.sub(r"\s*\{'error':.*", "", raw).strip()
    return f"Live Groq AI request failed ({model_hint}): {clean[:180]}"


def _build_messages(
    prompt: str,
    *,
    system_instruction: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
    image_mime_type: str = "image/jpeg",
    history_messages: Optional[list[dict[str, str]]] = None,
) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})

    if history_messages:
        for turn in history_messages:
            role = turn.get("role")
            content = str(turn.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    if image_bytes:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        user_content: Any = [
            {"type": "image_url", "image_url": {"url": f"data:{image_mime_type};base64,{b64}"}},
            {"type": "text", "text": prompt},
        ]
    else:
        user_content = prompt

    if prompt or image_bytes:
        messages.append({"role": "user", "content": user_content})
    return messages


def _model_payload_options(
    model_name: str,
    *,
    has_images: bool,
    max_tokens: Optional[int],
    response_mime_type: Optional[str],
) -> dict[str, Any]:
    low = model_name.lower()
    opts: dict[str, Any] = {}

    if "gpt-oss" in low:
        opts["reasoning_effort"] = "low"
        opts["max_tokens"] = max_tokens or 2000
    elif "qwen" in low:
        opts["reasoning_effort"] = "none"
        opts["max_tokens"] = max_tokens or (350 if has_images else 750)
    else:
        opts["max_tokens"] = max_tokens or (600 if has_images else 1000)

    if response_mime_type == "application/json":
        opts["response_format"] = {"type": "json_object"}
    return opts


def _post_chat_completion(
    url: str,
    api_key: str,
    payload: dict[str, Any],
    timeout_s: float,
) -> httpx.Response:
    return httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=timeout_s,
    )


def generate_groq_content(
    prompt: str,
    *,
    temperature: float = 0.25,
    system_instruction: Optional[str] = None,
    response_mime_type: Optional[str] = None,
    timeout_ms: int = 20000,
    preferred_model: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
    image_mime_type: str = "image/jpeg",
    max_tokens: Optional[int] = None,
    history_messages: Optional[list[dict[str, str]]] = None,
) -> tuple[str, str]:
    """
    Call Groq Chat Completions API across candidate models.
    Returns (response_text, model_used). Raises GroqUnavailableError cleanly on failure.
    """
    api_key = (getattr(cfg, "GROQ_API_KEY", "") or "").strip()
    if not api_key:
        raise GroqUnavailableError("GROQ_API_KEY is not configured on the backend.")

    url = (getattr(cfg, "GROQ_BASE_URL", "") or "https://api.groq.com/openai/v1/chat/completions").strip()
    has_images = bool(image_bytes)
    candidates = build_candidate_models(preferred_model, has_images=has_images)
    messages = _build_messages(
        prompt,
        system_instruction=system_instruction,
        image_bytes=image_bytes,
        image_mime_type=image_mime_type,
        history_messages=history_messages,
    )
    timeout_s = max(5.0, timeout_ms / 1000.0)

    last_exc: Optional[Exception] = None
    last_status: Optional[int] = None
    last_model = candidates[0]

    for model_name in candidates:
        last_model = model_name
        opts = _model_payload_options(
            model_name,
            has_images=has_images,
            max_tokens=max_tokens,
            response_mime_type=response_mime_type,
        )
        payload: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
            **opts,
        }

        try:
            resp = _post_chat_completion(url, api_key, payload, timeout_s)
            if resp.status_code == 400 and ("response_format" in payload or "reasoning_effort" in payload):
                # Some models reject strict json_object or reasoning_effort; retry cleanly without them.
                relaxed_payload = {
                    "model": model_name,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": payload["max_tokens"],
                }
                resp = _post_chat_completion(url, api_key, relaxed_payload, timeout_s)

            if not resp.is_success:
                last_status = resp.status_code
                err_msg = f"HTTP {resp.status_code}: {resp.text[:300]}"
                last_exc = RuntimeError(err_msg)
                logger.warning("Groq %s failed: %s", model_name, err_msg)
                if _is_fatal_auth_error(resp.status_code, resp.text):
                    break
                continue

            data = resp.json()
            text = str(data["choices"][0]["message"]["content"] or "").strip()
            if text:
                if model_name != candidates[0]:
                    logger.info("Groq succeeded via fallback model %s", model_name)
                return text, model_name
            last_exc = RuntimeError(f"Groq {model_name} returned empty content.")
        except Exception as exc:
            last_exc = exc
            logger.warning("Groq %s failed: %s", model_name, exc)
            if _is_network_unreachable(exc):
                break

    raise GroqUnavailableError(_format_provider_error(last_model, last_status, last_exc))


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
