"""
gemini_client.py - Resilient multimodal AI client for vision, chat, and advisory.
Handles:
  1. Vertex AI Express API keys (AQ.*) with automatic `vertexai=True` routing.
  2. Standard Google AI Studio API keys (AIza*) and optional GEMINI_BASE_URL proxy.
  3. Multi-model fallback across active Gemini models on 400/404/429/503 errors.
  4. Optional global OpenAI-compatible provider fallback (GROQ_API_KEY, OPENROUTER_API_KEY,
     OPENAI_API_KEY, or AI_FALLBACK_URL + AI_FALLBACK_KEY) when Google AI Studio is
     geo-restricted (400 FAILED_PRECONDITION) in the server's hosting region.
No fabricated/canned AI responses: raises GeminiUnavailableError cleanly if all fail.
"""
from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any, Optional

import httpx
from google import genai
from google.genai import types

import app.config as cfg

logger = logging.getLogger("biochar.gemini")

LIVE_GEMINI_FALLBACKS: tuple[str, ...] = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.5-pro",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
)


class GeminiUnavailableError(RuntimeError):
    """Raised when no configured AI model can complete the request."""


def build_candidate_models(preferred: Optional[str] = None) -> list[str]:
    primary = (preferred or getattr(cfg, "GEMINI_MODEL", "") or "gemini-2.5-flash").strip()
    seen: set[str] = set()
    ordered: list[str] = []
    for m in [primary, *LIVE_GEMINI_FALLBACKS]:
        if m and m not in seen:
            seen.add(m)
            ordered.append(m)
    return ordered


def _is_fatal_auth_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "api_key_invalid",
            "invalid api key",
            "api key not valid",
            "403",
            "permission_denied",
            "permission denied",
            "caller does not have permission",
        )
    )


def _is_location_blocked(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "user location is not supported" in msg or "failed_precondition" in msg


def _is_network_unreachable(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in ("getaddrinfo", "name or service not known", "nodename nor servname", "connecterror", "connection refused"))


def _format_provider_error(model_hint: str, exc: Optional[Exception]) -> str:
    raw = str(exc or "Unknown AI provider error")
    low = raw.lower()
    if "403" in low or "permission_denied" in low or "permission denied" in low:
        return (
            "Google API rejected GEMINI_API_KEY with 403 PERMISSION_DENIED. "
            "Enable Vertex AI API & billing for an AQ.* Express key in Google Cloud Console, "
            "switch GEMINI_API_KEY to an active AI Studio AIza* key (supported region), "
            "or set GROQ_API_KEY / OPENROUTER_API_KEY."
        )
    if "user location is not supported" in low:
        return (
            f"Google AI blocked requests from this backend's region/IP ({model_hint}). "
            "Use a billing-enabled Vertex AI Express API key (AQ.*), host the backend in a supported US region "
            "(e.g. Render Oregon), or configure GROQ_API_KEY / OPENROUTER_API_KEY."
        )
    if "api_key_invalid" in low or "api key not valid" in low:
        return "Configured Gemini API key is invalid or expired. Check GEMINI_API_KEY on the backend."
    if "429" in low or "resource_exhausted" in low or "quota" in low:
        return f"AI rate limit or quota reached on {model_hint}. Retry shortly or add a fallback key."
    clean = re.sub(r"\s*\{'error':.*", "", raw).strip()
    return f"Live AI request failed ({model_hint}): {clean[:180]}"


def _extract_images_and_messages(
    contents: Any,
    system_instruction: Optional[str],
) -> list[dict[str, Any]]:
    """Convert google-genai prompt/Parts/Content history into OpenAI Chat Completions messages."""
    messages: list[dict[str, Any]] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})

    def _parts_to_openai_content(parts: list[Any]) -> Any:
        blocks: list[dict[str, Any]] = []
        for item in parts:
            if isinstance(item, str):
                if item.strip():
                    blocks.append({"type": "text", "text": item})
            elif isinstance(item, types.Part):
                if getattr(item, "text", None):
                    blocks.append({"type": "text", "text": item.text})
                elif getattr(item, "inline_data", None) and item.inline_data.data:
                    mime = item.inline_data.mime_type or "image/jpeg"
                    b64 = base64.b64encode(item.inline_data.data).decode("ascii")
                    blocks.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
        if len(blocks) == 1 and blocks[0]["type"] == "text":
            return blocks[0]["text"]
        return blocks or ""

    if isinstance(contents, str):
        messages.append({"role": "user", "content": contents})
    elif isinstance(contents, list) and contents and all(isinstance(c, types.Content) for c in contents):
        for turn in contents:
            role = "assistant" if turn.role == "model" else "user"
            messages.append({"role": role, "content": _parts_to_openai_content(list(turn.parts or []))})
    elif isinstance(contents, list):
        messages.append({"role": "user", "content": _parts_to_openai_content(contents)})
    else:
        messages.append({"role": "user", "content": str(contents)})
    return messages


def _has_image_blocks(messages: list[dict[str, Any]]) -> bool:
    for m in messages:
        c = m.get("content")
        if isinstance(c, list) and any(b.get("type") == "image_url" for b in c if isinstance(b, dict)):
            return True
    return False


def _call_openai_compat_fallbacks(
    contents: Any,
    *,
    temperature: float,
    system_instruction: Optional[str],
    response_mime_type: Optional[str],
    timeout_ms: int,
) -> Optional[tuple[str, str]]:
    messages = _extract_images_and_messages(contents, system_instruction)
    has_images = _has_image_blocks(messages)

    providers: list[tuple[str, str, str, str]] = []
    custom_url = getattr(cfg, "AI_FALLBACK_URL", "").strip()
    custom_key = getattr(cfg, "AI_FALLBACK_KEY", "").strip()
    custom_model = getattr(cfg, "AI_FALLBACK_MODEL", "").strip()
    if custom_url and custom_key:
        providers.append(("custom", custom_url, custom_key, custom_model or "gpt-4o-mini"))

    groq_key = getattr(cfg, "GROQ_API_KEY", "").strip()
    if groq_key:
        groq_model = (
            "meta-llama/llama-4-scout-17b-16e-instruct"
            if has_images
            else "llama-3.3-70b-versatile"
        )
        providers.append(("groq", "https://api.groq.com/openai/v1/chat/completions", groq_key, groq_model))

    openrouter_key = getattr(cfg, "OPENROUTER_API_KEY", "").strip()
    if openrouter_key:
        providers.append(
            ("openrouter", "https://openrouter.ai/api/v1/chat/completions", openrouter_key, "google/gemini-2.5-flash")
        )

    openai_key = getattr(cfg, "OPENAI_API_KEY", "").strip()
    if openai_key:
        providers.append(("openai", "https://api.openai.com/v1/chat/completions", openai_key, "gpt-4o-mini"))

    if not providers:
        return None

    timeout_s = max(5.0, timeout_ms / 1000.0)
    for provider_name, url, key, model_name in providers:
        payload: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
        }
        if response_mime_type == "application/json" and provider_name != "groq":
            payload["response_format"] = {"type": "json_object"}
        try:
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=payload,
                timeout=timeout_s,
            )
            resp.raise_for_status()
            data = resp.json()
            text = str(data["choices"][0]["message"]["content"] or "").strip()
            if text:
                logger.info("AI fallback succeeded via %s (%s)", provider_name, model_name)
                return text, f"{provider_name}/{model_name}"
        except Exception as exc:
            logger.warning("OpenAI-compat fallback %s (%s) failed: %s", provider_name, model_name, exc)
    return None


def _build_client_modes(api_key: str, timeout_ms: int) -> list[tuple[str, genai.Client]]:
    """Order Google GenAI client configurations intelligently based on key type & env."""
    base_url = getattr(cfg, "GEMINI_BASE_URL", "").strip() or None
    use_vertex_flag = getattr(cfg, "GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in ("1", "true", "yes")
    project = getattr(cfg, "VERTEXAI_PROJECT", "").strip()
    location = getattr(cfg, "VERTEXAI_LOCATION", "").strip() or "us-central1"

    http_opts = types.HttpOptions(timeout=timeout_ms, base_url=base_url) if base_url else types.HttpOptions(timeout=timeout_ms)
    modes: list[tuple[str, genai.Client]] = []

    if project and use_vertex_flag:
        modes.append(("vertex_project", genai.Client(vertexai=True, project=project, location=location, http_options=http_opts)))

    if api_key:
        if api_key.startswith("AQ.") or use_vertex_flag:
            # Vertex AI Express Mode keys MUST use vertexai=True so requests go to aiplatform.googleapis.com
            modes.append(("vertex_express", genai.Client(vertexai=True, api_key=api_key, http_options=http_opts)))
            if not base_url:
                v1_opts = types.HttpOptions(api_version="v1", timeout=timeout_ms)
                modes.append(("vertex_express_v1", genai.Client(vertexai=True, api_key=api_key, http_options=v1_opts)))
        else:
            modes.append(("ai_studio", genai.Client(api_key=api_key, http_options=http_opts)))
            modes.append(("vertex_express", genai.Client(vertexai=True, api_key=api_key, http_options=http_opts)))

    return modes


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
    Call Google GenAI across Vertex AI Express / AI Studio modes and live Gemini models,
    then optional global OpenAI-compatible fallbacks if configured.
    Returns (response_text, model_used). Raises GeminiUnavailableError cleanly on failure.
    """
    api_key = (getattr(cfg, "GEMINI_API_KEY", "") or "").strip()
    client_modes = _build_client_modes(api_key, timeout_ms)
    candidates = build_candidate_models(preferred_model)

    last_exc: Optional[Exception] = None
    last_model = candidates[0]

    if client_modes:
        config_kwargs: dict[str, Any] = {"temperature": temperature}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if response_mime_type:
            config_kwargs["response_mime_type"] = response_mime_type
        gen_config = types.GenerateContentConfig(**config_kwargs)

        for mode_label, client in client_modes:
            mode_blocked = False
            for model_name in candidates:
                last_model = model_name
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=gen_config,
                    )
                    text = (getattr(response, "text", None) or "").strip()
                    if text:
                        if model_name != candidates[0] or mode_label != client_modes[0][0]:
                            logger.info("Gemini succeeded via %s/%s", mode_label, model_name)
                        return text, model_name
                except Exception as exc:
                    last_exc = exc
                    logger.warning("Gemini %s/%s failed: %s", mode_label, model_name, exc)
                    if _is_fatal_auth_error(exc) or _is_network_unreachable(exc):
                        mode_blocked = True
                        break
                    if _is_location_blocked(exc):
                        # Geo-block applies to the endpoint/mode; try next mode/provider cleanly
                        mode_blocked = True
                        break
            if last_exc and _is_network_unreachable(last_exc):
                break
            if last_exc and _is_fatal_auth_error(last_exc) and not mode_blocked:
                continue

    fallback_res = _call_openai_compat_fallbacks(
        contents,
        temperature=temperature,
        system_instruction=system_instruction,
        response_mime_type=response_mime_type,
        timeout_ms=timeout_ms,
    )
    if fallback_res is not None:
        return fallback_res

    if not api_key and not client_modes:
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured on the backend.")

    raise GeminiUnavailableError(_format_provider_error(last_model, last_exc))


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
