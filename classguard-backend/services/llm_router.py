"""
Multi-provider LLM moderation router with automatic failover.

ClassGuard does not depend on a single AI provider. This router tries the
configured providers in priority order (default: Gemini -> Groq -> OpenRouter).
When a provider is out of quota (HTTP 429) or errors, the router transparently
fails over to the next provider. Only if EVERY configured provider fails does it
return the fail-closed MODERATION_FALLBACK (available=False), so the pipeline
alerts a human instead of silently passing content.

Text moderation runs through all three providers. Audio is handled by Gemini
natively (transcribe + moderate in one call); if Gemini is unavailable we fall
back to Groq Whisper for transcription and then moderate the transcript through
the normal text chain.

The pipeline imports `moderate` / `moderate_audio` from THIS module (not directly
from gemini_service) so failover is automatic everywhere.
"""

import base64
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import httpx

from core.config import settings
from core.logging_config import get_logger, log_event
from prompts.moderation import build_audio_moderation_prompt, build_moderation_prompt
from services.gemini_service import (
    AUDIO_TIMEOUT,
    MODERATION_FALLBACK,
    REQUEST_TIMEOUT,
    RateLimitError,
    _extract_json,
    _normalize_moderation,
    _post_gemini,
)

logger = get_logger("classguard.llm_router")

# OpenAI-compatible chat endpoints.
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TRANSCRIBE_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"

_SYSTEM_INSTRUCTION = (
    "You are a strict classroom content-moderation engine. "
    "Reply with ONLY a single raw JSON object — no markdown, no prose."
)


async def _chat_moderate(
    *,
    url: str,
    api_key: str,
    model: str,
    prompt: str,
    json_mode: bool,
    timeout: float,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Call an OpenAI-compatible chat API and normalize the moderation JSON."""
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)

    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM_INSTRUCTION},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
    }
    if json_mode:
        # Supported by Groq + OpenAI-style providers; the prompt already says JSON.
        payload["response_format"] = {"type": "json_object"}

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 429:
            raise RateLimitError(resp.text[:200])
        resp.raise_for_status()
        body = resp.json()

    content = body["choices"][0]["message"]["content"]
    return _normalize_moderation(_extract_json(content))


# --------------------------------------------------------------------------- #
# Per-provider TEXT callables: prompt -> normalized moderation dict
# --------------------------------------------------------------------------- #
async def _gemini_text(prompt: str) -> Dict[str, Any]:
    return await _post_gemini([{"text": prompt}])


async def _groq_text(prompt: str) -> Dict[str, Any]:
    return await _chat_moderate(
        url=GROQ_CHAT_URL,
        api_key=settings.GROQ_API_KEY,
        model=settings.GROQ_MODEL,
        prompt=prompt,
        json_mode=True,
        timeout=REQUEST_TIMEOUT,
    )


async def _openrouter_text(prompt: str) -> Dict[str, Any]:
    return await _chat_moderate(
        url=OPENROUTER_CHAT_URL,
        api_key=settings.OPENROUTER_API_KEY,
        model=settings.OPENROUTER_MODEL,
        prompt=prompt,
        json_mode=False,  # not all OpenRouter models accept response_format
        timeout=REQUEST_TIMEOUT,
        extra_headers={"X-Title": "ClassGuard AI"},
    )


# name -> (callable, is-configured predicate)
_TEXT_PROVIDERS: Dict[str, Tuple[Callable[[str], Awaitable[Dict[str, Any]]], Callable[[], bool]]] = {
    "gemini": (_gemini_text, lambda: bool(settings.GEMINI_API_KEY)),
    "groq": (_groq_text, lambda: bool(settings.GROQ_API_KEY)),
    "openrouter": (_openrouter_text, lambda: bool(settings.OPENROUTER_API_KEY)),
}


def _fail_closed() -> Dict[str, Any]:
    fallback = dict(MODERATION_FALLBACK)
    fallback["provider"] = None
    return fallback


async def moderate(
    utterance: str,
    context: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Moderate a text utterance, failing over across providers in priority order.

    Returns the canonical moderation schema plus a "provider" key naming which
    provider served it (None when all failed -> fail closed).
    """
    prompt = build_moderation_prompt(utterance, context=context, language_hint=language_hint)
    tried: List[str] = []

    for name in settings.LLM_PROVIDER_ORDER:
        entry = _TEXT_PROVIDERS.get(name)
        if not entry:
            continue
        call, is_configured = entry
        if not is_configured():
            continue  # no key -> skip silently

        tried.append(name)
        try:
            result = await call(prompt)
            result["provider"] = name
            log_event(logger, "INFO", "moderated via provider", provider=name)
            return result
        except RateLimitError as exc:
            log_event(logger, "WARNING", "provider quota exhausted; failing over",
                      provider=name, detail=str(exc)[:120])
            continue
        except Exception as exc:  # noqa: BLE001 - any error -> try next provider
            log_event(logger, "WARNING", "provider error; failing over",
                      provider=name, detail=str(exc)[:120])
            continue

    log_event(logger, "ERROR", "all moderation providers failed", tried=tried)
    return _fail_closed()


# --------------------------------------------------------------------------- #
# Audio
# --------------------------------------------------------------------------- #
async def _gemini_audio(prompt: str, audio_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    encoded = base64.b64encode(audio_bytes).decode("utf-8")
    return await _post_gemini(
        [{"text": prompt}, {"inline_data": {"mime_type": mime_type, "data": encoded}}]
    )


async def _groq_transcribe(audio_bytes: bytes, mime_type: str) -> str:
    """Transcribe audio via Groq Whisper. Returns plain text ('' if empty)."""
    files = {"file": ("audio.webm", audio_bytes, mime_type)}
    data = {"model": settings.GROQ_TRANSCRIBE_MODEL, "response_format": "text"}
    headers = {"Authorization": f"Bearer {settings.GROQ_API_KEY}"}
    async with httpx.AsyncClient(timeout=AUDIO_TIMEOUT) as client:
        resp = await client.post(GROQ_TRANSCRIBE_URL, headers=headers, data=data, files=files)
        if resp.status_code == 429:
            raise RateLimitError(resp.text[:200])
        resp.raise_for_status()
        return resp.text.strip()


async def moderate_audio(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    context: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Transcribe + moderate an audio clip with provider failover.

    1. Gemini native (transcribe + moderate in one call).
    2. Groq Whisper transcription -> text moderation chain (Groq/OpenRouter).
    Fails closed if every path is unavailable.
    """
    order = settings.LLM_PROVIDER_ORDER

    # 1. Gemini native multimodal.
    if "gemini" in order and settings.GEMINI_API_KEY:
        audio_prompt = build_audio_moderation_prompt(context=context, language_hint=language_hint)
        try:
            result = await _gemini_audio(audio_prompt, audio_bytes, mime_type)
            result["provider"] = "gemini"
            log_event(logger, "INFO", "audio moderated via provider", provider="gemini")
            return result
        except RateLimitError as exc:
            log_event(logger, "WARNING", "gemini audio quota exhausted; failing over",
                      detail=str(exc)[:120])
        except Exception as exc:  # noqa: BLE001
            log_event(logger, "WARNING", "gemini audio error; failing over",
                      detail=str(exc)[:120])

    # 2. Groq Whisper transcription, then moderate the transcript via the text chain.
    if "groq" in order and settings.GROQ_API_KEY:
        try:
            transcript = await _groq_transcribe(audio_bytes, mime_type)
            if transcript:
                result = await moderate(transcript, context=context, language_hint=language_hint)
                result["transcript"] = transcript
                log_event(logger, "INFO", "audio transcribed via groq whisper",
                          provider=result.get("provider"))
                return result
        except RateLimitError as exc:
            log_event(logger, "WARNING", "groq transcription quota exhausted",
                      detail=str(exc)[:120])
        except Exception as exc:  # noqa: BLE001
            log_event(logger, "WARNING", "groq transcription error", detail=str(exc)[:120])

    log_event(logger, "ERROR", "all audio moderation providers failed")
    return _fail_closed()
