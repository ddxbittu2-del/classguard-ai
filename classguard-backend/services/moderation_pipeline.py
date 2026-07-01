"""
Moderation pipeline for ClassGuard AI.

Sits between the raw Gemini model output and the database/notification layer.
Responsibilities:
  - Apply confidence-threshold POLICY to turn a model judgement into a concrete
    decision (auto-clear / human-review / escalate) — the core false-positive
    reduction mechanism (low-confidence flags go to humans, not auto-confirm).
  - Multi-stage verification: re-check genuinely borderline high-severity items.
  - Build the rolling CONTEXT WINDOW from recent utterances.

The policy functions are PURE (no I/O) so they are unit-testable without network
or DB access.
"""

import re
from typing import Any, Dict, List, Optional

from core.config import settings
from core.logging_config import get_logger, log_event
from prompts.moderation import PROMPT_VERSION, SEVERITIES
from services.llm_router import moderate, moderate_audio

logger = get_logger("classguard.pipeline")


# Standalone clock/timestamp tokens (e.g. "00:04", "1:23:45") that leak in from
# the capture layer and add noise the model must ignore.
_TIMESTAMP_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")


def clean_utterance(text: str) -> str:
    """Strip timestamp noise and collapse whitespace before moderation."""
    if not text:
        return text
    stripped = _TIMESTAMP_RE.sub(" ", text)
    return re.sub(r"\s+", " ", stripped).strip()


def _sev_index(severity: str) -> int:
    try:
        return SEVERITIES.index(severity)
    except ValueError:
        return 0


def build_context(recent_utterances: List[str]) -> List[str]:
    """Take the most recent N utterances (oldest -> newest) for the context window."""
    window = settings.CONTEXT_WINDOW
    cleaned = [clean_utterance(u) for u in recent_utterances if u and u.strip()]
    cleaned = [u for u in cleaned if u]
    return cleaned[-window:]


def apply_policy(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Turn a normalized model result into a final decision (PURE function).

    Adds:
      - requires_review: bool   (goes into the human review queue)
      - review_status:   "auto_cleared" | "pending"
      - uncertain:       bool   (flagged but below the review-confidence threshold)
      - should_email:    bool   (confident + severe enough to notify)
      - recommended_action: deterministic, may override the model's suggestion
    """
    decision = dict(result)
    flag = result["flag"]
    severity = result["severity"]
    confidence = result["confidence"]
    sev_idx = _sev_index(severity)
    email_idx = _sev_index(settings.EMAIL_MIN_SEVERITY)

    # FAIL CLOSED: the model could not judge this utterance (quota/network/parse
    # failure). Do NOT silently pass it as SAFE — route to a human and alert that
    # monitoring is degraded, so an exhausted key never means "everything clear".
    if not result.get("available", True):
        decision.update(
            {
                "requires_review": True,
                "review_status": "pending",
                "uncertain": True,
                "should_email": True,
                "recommended_action": "Queue for human review (monitoring unavailable)",
                "prompt_version": PROMPT_VERSION,
            }
        )
        return decision

    uncertain = False
    if not flag:
        # SAFE. Auto-clear, but very low confidence is still worth logging.
        requires_review = False
        review_status = "auto_cleared"
        recommended_action = (
            "Log only" if confidence < settings.LOW_CONFIDENCE_FLOOR else "No action"
        )
        should_email = False
    else:
        # Flagged. Human-in-the-loop: flagged items always enter the review queue.
        requires_review = True
        review_status = "pending"
        uncertain = confidence < settings.REVIEW_CONFIDENCE_THRESHOLD

        if severity == "CRITICAL" and not uncertain:
            recommended_action = "Escalate immediately"
        elif severity in settings.ESCALATE_SEVERITIES and not uncertain:
            recommended_action = "Queue for human review (priority)"
        else:
            recommended_action = "Queue for human review"

        # Email only when CONFIDENT and severe enough — avoids notification spam
        # on borderline flags. CRITICAL always notifies (above the low floor).
        confident = confidence >= settings.REVIEW_CONFIDENCE_THRESHOLD
        should_email = (sev_idx >= email_idx and confident) or (
            severity == "CRITICAL" and confidence >= settings.LOW_CONFIDENCE_FLOOR
        )

    decision.update(
        {
            "requires_review": requires_review,
            "review_status": review_status,
            "uncertain": uncertain,
            "should_email": should_email,
            "recommended_action": recommended_action,
            "prompt_version": PROMPT_VERSION,
        }
    )
    return decision


def _needs_verification(result: Dict[str, Any]) -> bool:
    """Borderline high-severity flags warrant a second, independent check."""
    return (
        result["flag"]
        and result["severity"] in settings.ESCALATE_SEVERITIES
        and settings.LOW_CONFIDENCE_FLOOR
        <= result["confidence"]
        < settings.REVIEW_CONFIDENCE_THRESHOLD
    )


def _merge_verifications(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """
    Combine two independent judgements of the same utterance.

    Agreement on a flag boosts confidence; disagreement lowers it (and routes to a
    human). The more severe judgement wins on severity/categories.
    """
    primary = a if _sev_index(a["severity"]) >= _sev_index(b["severity"]) else b
    merged = dict(primary)
    if a["flag"] == b["flag"]:
        # Agreement -> raise confidence toward the max.
        merged["confidence"] = min(1.0, max(a["confidence"], b["confidence"]) + 0.1)
    else:
        # Disagreement -> stay cautious.
        merged["confidence"] = min(a["confidence"], b["confidence"])
    cats = {c for c in a["categories"]} | {c for c in b["categories"]}
    merged["categories"] = sorted(cats)
    return merged


async def run_text_moderation(
    utterance: str,
    recent_utterances: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """Full text moderation: context -> model -> (verify) -> policy."""
    utterance = clean_utterance(utterance)
    context = build_context(recent_utterances or [])
    result = await moderate(utterance, context=context, language_hint=language_hint)

    if _needs_verification(result):
        log_event(logger, "INFO", "second-pass verification", severity=result["severity"],
                  confidence=result["confidence"])
        second = await moderate(utterance, context=context, language_hint=language_hint)
        result = _merge_verifications(result, second)

    decision = apply_policy(result)
    log_event(
        logger, "INFO", "moderation decision",
        flag=decision["flag"], severity=decision["severity"],
        confidence=decision["confidence"], uncertain=decision["uncertain"],
        categories=decision["categories"], action=decision["recommended_action"],
    )
    return decision


async def run_audio_moderation(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    recent_utterances: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """Full audio moderation: transcribe + moderate in one call -> policy."""
    context = build_context(recent_utterances or [])
    result = await moderate_audio(
        audio_bytes, mime_type=mime_type, context=context, language_hint=language_hint
    )
    decision = apply_policy(result)
    decision["transcript"] = result.get("transcript")
    log_event(
        logger, "INFO", "audio moderation decision",
        flag=decision["flag"], severity=decision["severity"],
        confidence=decision["confidence"], action=decision["recommended_action"],
    )
    return decision
