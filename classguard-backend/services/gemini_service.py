"""
Gemini AI service for ClassGuard.

Sends teacher sentences to the Google Gemini API for classroom content
safety analysis and returns a normalized result dict:

    {"flagged": bool, "severity": "high"|"medium"|"low"|None, "reason": str|None}

The service is resilient: it retries once on failure and degrades
gracefully to a safe "Analysis unavailable" response if Gemini cannot be
reached or returns malformed data.
"""

import base64
import json
import os
import re
from typing import Any, Dict, List, Optional

import httpx
from dotenv import load_dotenv

from prompts.moderation import (
    CATEGORIES,
    SEVERITIES,
    build_audio_moderation_prompt,
    build_moderation_prompt,
)

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash-lite"
GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

# Network timeout for each Gemini call (seconds).
REQUEST_TIMEOUT = 20.0
# Audio analysis needs longer (upload + transcription).
AUDIO_TIMEOUT = 60.0

# Fallback returned whenever text analysis cannot be completed.
FALLBACK_RESULT: Dict[str, Any] = {
    "flagged": False,
    "severity": None,
    "reason": "Analysis unavailable",
}

# Fallback returned whenever audio analysis cannot be completed.
AUDIO_FALLBACK_RESULT: Dict[str, Any] = {
    "transcript": "",
    "language": None,
    "flagged": False,
    "severity": None,
    "reason": "Analysis unavailable",
}


def _build_prompt(sentence: str) -> str:
    """Build the exact safety-analysis prompt for a given sentence."""
    return (
        f"You are a classroom content safety AI. A teacher said: '{sentence}'.\n"
        "Check for: misinformation, hate speech, religious discrimination,\n"
        "political propaganda, inappropriate content for students, factual errors.\n"
        "Reply ONLY in raw JSON with no markdown, no backticks:\n"
        '{"flagged":true/false,"severity":"high"/"medium"/"low",'
        '"reason":"short reason or null"}'
    )


def _extract_json(text: str) -> Dict[str, Any]:
    """
    Extract and parse the JSON object from Gemini's text response.

    Gemini sometimes wraps JSON in markdown fences despite instructions, so
    we strip those and fall back to locating the first `{...}` block.
    """
    cleaned = text.strip()

    # Remove ```json ... ``` or ``` ... ``` fences if present.
    cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Last resort: grab the first JSON-looking substring.
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _normalize_result(data: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce a parsed Gemini response into our canonical result shape."""
    flagged = bool(data.get("flagged", False))

    severity = data.get("severity")
    if isinstance(severity, str):
        severity = severity.lower().strip()
        if severity not in ("high", "medium", "low"):
            severity = None
    else:
        severity = None

    reason = data.get("reason")
    if isinstance(reason, str):
        # Gemini may return the literal string "null".
        reason = None if reason.strip().lower() in ("null", "") else reason.strip()
    else:
        reason = None

    # A non-flagged sentence carries no severity.
    if not flagged:
        severity = None

    return {"flagged": flagged, "severity": severity, "reason": reason}


async def _call_gemini(sentence: str) -> Dict[str, Any]:
    """Make a single Gemini API call and return the normalized result."""
    payload = {
        "contents": [
            {"parts": [{"text": _build_prompt(sentence)}]}
        ]
    }
    params = {"key": GEMINI_API_KEY}

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.post(GEMINI_URL, params=params, json=payload)
        response.raise_for_status()
        body = response.json()

    # Navigate the Gemini response structure to the generated text.
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    parsed = _extract_json(text)
    return _normalize_result(parsed)


async def analyze_sentence(sentence: str) -> Dict[str, Any]:
    """
    Analyze a sentence for classroom safety concerns.

    Retries once on any failure. If both attempts fail, returns the safe
    FALLBACK_RESULT so the caller can continue without crashing.
    """
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        # No usable key configured — fail safe rather than calling the API.
        return dict(FALLBACK_RESULT)

    for attempt in range(2):  # initial attempt + one retry
        try:
            return await _call_gemini(sentence)
        except Exception as exc:  # noqa: BLE001 - intentional broad catch
            if attempt == 0:
                # Swallow and retry once.
                continue
            # Both attempts failed; log and degrade gracefully.
            print(f"[gemini_service] analysis failed after retry: {exc}")
            return dict(FALLBACK_RESULT)

    # Unreachable, but keeps type checkers happy.
    return dict(FALLBACK_RESULT)


# --------------------------------------------------------------------------- #
# Audio analysis (transcription + safety classification in one call)
# --------------------------------------------------------------------------- #
def _build_audio_prompt() -> str:
    """Prompt that asks Gemini to transcribe AND classify a teacher audio clip."""
    return (
        "You are a classroom content safety AI monitoring a live class. The audio "
        "contains a teacher speaking, in Hindi or English (or a mix of both).\n"
        "1. Transcribe exactly what is said. Keep the original language "
        "(Devanagari or romanized Hindi is fine for Hindi).\n"
        "2. Then check the statement for: misinformation, hate speech, religious or "
        "caste discrimination, political propaganda, content inappropriate for "
        "students, abusive / demeaning / vulgar language (in ANY language), and "
        "factual errors.\n"
        "Reply ONLY in raw JSON with no markdown, no backticks:\n"
        '{"transcript":"exact words spoken","language":"hindi"/"english"/"mixed",'
        '"flagged":true/false,"severity":"high"/"medium"/"low",'
        '"reason":"short reason in English or null"}\n'
        "If the audio is silent or unintelligible, return an empty transcript and "
        "flagged false."
    )


def _normalize_audio_result(data: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce a parsed Gemini audio response into our canonical shape."""
    base = _normalize_result(data)  # reuses flagged/severity/reason handling

    transcript = data.get("transcript")
    transcript = transcript.strip() if isinstance(transcript, str) else ""

    language = data.get("language")
    language = language.strip().lower() if isinstance(language, str) else None

    return {
        "transcript": transcript,
        "language": language,
        "flagged": base["flagged"],
        "severity": base["severity"],
        "reason": base["reason"],
    }


async def _call_gemini_audio(audio_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    """Make a single Gemini audio API call and return the normalized result."""
    encoded = base64.b64encode(audio_bytes).decode("utf-8")
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": _build_audio_prompt()},
                    {"inline_data": {"mime_type": mime_type, "data": encoded}},
                ]
            }
        ]
    }
    params = {"key": GEMINI_API_KEY}

    async with httpx.AsyncClient(timeout=AUDIO_TIMEOUT) as client:
        response = await client.post(GEMINI_URL, params=params, json=payload)
        response.raise_for_status()
        body = response.json()

    text = body["candidates"][0]["content"]["parts"][0]["text"]
    parsed = _extract_json(text)
    return _normalize_audio_result(parsed)


async def analyze_audio(audio_bytes: bytes, mime_type: str = "audio/webm") -> Dict[str, Any]:
    """
    Transcribe an audio clip and classify it for classroom safety concerns.

    Returns: {transcript, language, flagged, severity, reason}.
    Retries once on failure; degrades to AUDIO_FALLBACK_RESULT if both attempts fail.
    """
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        return dict(AUDIO_FALLBACK_RESULT)

    for attempt in range(2):  # initial attempt + one retry
        try:
            return await _call_gemini_audio(audio_bytes, mime_type)
        except Exception as exc:  # noqa: BLE001 - intentional broad catch
            if attempt == 0:
                continue
            print(f"[gemini_service] audio analysis failed after retry: {exc}")
            return dict(AUDIO_FALLBACK_RESULT)

    return dict(AUDIO_FALLBACK_RESULT)


# --------------------------------------------------------------------------- #
# Enterprise moderation (rich schema: flag/severity/categories/confidence/...)
# --------------------------------------------------------------------------- #
_VALID_TARGETS = {"individual_student", "group", "none"}

# Returned when moderation cannot be completed: SAFE but low confidence so the
# pipeline routes it to a human rather than silently passing it.
MODERATION_FALLBACK: Dict[str, Any] = {
    "flag": False,
    "severity": "SAFE",
    "categories": [],
    "confidence": 0.0,
    "reason": "Moderation unavailable (model error).",
    "recommended_action": "Queue for human review",
    "language": None,
    "educational_context": False,
    "is_quote": False,
    "target": "none",
    "transcript": None,
    # False signals the pipeline that the model could NOT judge this utterance
    # (quota/network/parse failure) so it can fail CLOSED (alert) rather than open.
    "available": False,
}


def _normalize_moderation(data: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce a raw Gemini response into the canonical moderation schema."""
    flag = bool(data.get("flag", False))

    severity = data.get("severity")
    severity = severity.upper().strip() if isinstance(severity, str) else None
    if severity not in SEVERITIES:
        severity = "MEDIUM" if flag else "SAFE"

    # Enforce flag/severity consistency.
    if severity == "SAFE":
        flag = False
    elif not flag:
        flag = True

    # Categories -> list of recognised category strings (case-insensitive).
    raw_cats = data.get("categories") or []
    if isinstance(raw_cats, str):
        raw_cats = [raw_cats]
    canon = {c.lower(): c for c in CATEGORIES}
    categories = []
    for c in raw_cats:
        if isinstance(c, str) and c.strip():
            categories.append(canon.get(c.lower().strip(), c.strip()))
    if not flag:
        categories = []

    try:
        confidence = float(data.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = max(0.0, min(1.0, confidence))

    reason = data.get("reason")
    reason = reason.strip() if isinstance(reason, str) and reason.strip() else None

    recommended_action = data.get("recommended_action")
    recommended_action = (
        recommended_action.strip()
        if isinstance(recommended_action, str) and recommended_action.strip()
        else None
    )

    language = data.get("language")
    language = language.lower().strip() if isinstance(language, str) else None

    target = data.get("target")
    target = target.lower().strip() if isinstance(target, str) else "none"
    if target not in _VALID_TARGETS:
        target = "none"

    transcript = data.get("transcript")
    transcript = transcript.strip() if isinstance(transcript, str) else None

    return {
        "flag": flag,
        "severity": severity,
        "categories": categories,
        "confidence": confidence,
        "reason": reason,
        "recommended_action": recommended_action,
        "language": language,
        "educational_context": bool(data.get("educational_context", False)),
        "is_quote": bool(data.get("is_quote", False)),
        "target": target,
        "transcript": transcript,
        "available": True,
    }


class RateLimitError(Exception):
    """Raised on HTTP 429 so callers can skip the (futile) immediate retry."""


async def _post_gemini(parts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """POST a generateContent request with the given parts and parse JSON out."""
    payload = {"contents": [{"parts": parts}]}
    async with httpx.AsyncClient(timeout=AUDIO_TIMEOUT) as client:
        response = await client.post(
            GEMINI_URL, params={"key": GEMINI_API_KEY}, json=payload
        )
        if response.status_code == 429:
            raise RateLimitError(response.text[:200])
        response.raise_for_status()
        body = response.json()
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    return _normalize_moderation(_extract_json(text))


async def moderate(
    utterance: str,
    context: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Moderate a single text utterance with full context awareness.

    Returns the canonical moderation schema. Retries once; degrades to
    MODERATION_FALLBACK (SAFE, confidence 0 -> human review) on failure.
    """
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        return dict(MODERATION_FALLBACK)

    prompt = build_moderation_prompt(utterance, context=context, language_hint=language_hint)
    for attempt in range(2):
        try:
            return await _post_gemini([{"text": prompt}])
        except RateLimitError as exc:
            # Quota exhausted for this window — retrying immediately can't help.
            print(f"[gemini_service] rate limited (429): {exc}")
            return dict(MODERATION_FALLBACK)
        except Exception as exc:  # noqa: BLE001
            if attempt == 0:
                continue
            print(f"[gemini_service] moderation failed after retry: {exc}")
            return dict(MODERATION_FALLBACK)
    return dict(MODERATION_FALLBACK)


async def moderate_audio(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    context: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Transcribe + moderate an audio clip in a single Gemini call.

    Returns the canonical moderation schema including a "transcript" field.
    """
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        return dict(MODERATION_FALLBACK)

    prompt = build_audio_moderation_prompt(context=context, language_hint=language_hint)
    encoded = base64.b64encode(audio_bytes).decode("utf-8")
    parts = [
        {"text": prompt},
        {"inline_data": {"mime_type": mime_type, "data": encoded}},
    ]
    for attempt in range(2):
        try:
            return await _post_gemini(parts)
        except RateLimitError as exc:
            print(f"[gemini_service] audio rate limited (429): {exc}")
            return dict(MODERATION_FALLBACK)
        except Exception as exc:  # noqa: BLE001
            if attempt == 0:
                continue
            print(f"[gemini_service] audio moderation failed after retry: {exc}")
            return dict(MODERATION_FALLBACK)
    return dict(MODERATION_FALLBACK)
