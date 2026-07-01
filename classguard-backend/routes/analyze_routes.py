"""
Analyze routes — text and audio moderation.

Both endpoints run the full moderation pipeline (context window -> Gemini ->
policy), persist the rich decision, update session counters, fire email alerts
on confident severe content, and write an audit-log entry for flagged items.

Response shapes stay backward-compatible with the existing dashboard
(`flagged`, `severity`, `reason`, `transcript`), while the richer fields are
persisted and exposed via the /moderation endpoints.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from auth import get_current_user
from core.config import settings
from database import (
    audit_logs_collection,
    sessions_collection,
    transcripts_collection,
)
from schemas import AnalyzeRequest, AnalyzeResponse, AudioAnalyzeResponse
from services.moderation_pipeline import run_audio_moderation, run_text_moderation
from services.notify_service import send_alert_email

router = APIRouter(prefix="/analyze", tags=["Analyze"])


async def _recent_context(session_id: str) -> List[str]:
    """Fetch the last N utterances for a session (oldest -> newest) for context."""
    cursor = (
        transcripts_collection.find({"session_id": session_id})
        .sort("timestamp", -1)
        .limit(settings.CONTEXT_WINDOW)
    )
    docs = await cursor.to_list(length=settings.CONTEXT_WINDOW)
    return [d["sentence"] for d in reversed(docs) if d.get("sentence")]


async def _get_owned_session(session_id: str, user: Dict[str, Any]) -> Dict[str, Any]:
    session = await sessions_collection.find_one(
        {"_id": session_id, "user_id": user["id"]}
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Session not found"
        )
    return session


async def _persist_decision(
    session: Dict[str, Any],
    user: Dict[str, Any],
    sentence: str,
    decision: Dict[str, Any],
) -> Tuple[str, datetime, bool]:
    """
    Store a moderated utterance, update counters, email + audit if needed.

    Returns (transcript_id, timestamp, emailed).
    """
    timestamp = datetime.utcnow()
    flagged = decision["flag"]

    doc = {
        "session_id": session["_id"],
        "user_id": user["id"],
        "sentence": sentence,
        "timestamp": timestamp,
        "flagged": flagged,
        "severity": decision["severity"],
        "reason": decision["reason"],
        "categories": decision["categories"],
        "confidence": decision["confidence"],
        "recommended_action": decision["recommended_action"],
        "review_status": decision["review_status"],
        "uncertain": decision["uncertain"],
        "language": decision["language"],
        "target": decision["target"],
        "educational_context": decision["educational_context"],
        "is_quote": decision["is_quote"],
        "prompt_version": decision.get("prompt_version"),
    }
    insert = await transcripts_collection.insert_one(doc)
    transcript_id = str(insert.inserted_id)

    increments = {"total_sentences": 1}
    if flagged:
        increments["total_flags"] = 1
    await sessions_collection.update_one(
        {"_id": session["_id"]}, {"$inc": increments}
    )

    if flagged:
        # Audit every auto-detected flag.
        await audit_logs_collection.insert_one(
            {
                "user_id": user["id"],
                "session_id": session["_id"],
                "transcript_id": transcript_id,
                "action": "auto_flagged",
                "actor": "system",
                "details": f"{decision['severity']} ({decision['confidence']:.2f}) "
                f"{', '.join(decision['categories'])}",
                "timestamp": timestamp,
            }
        )

    # Email is driven by should_email, NOT by flagged: this also covers the
    # fail-closed "monitoring unavailable" alert (flag=False, should_email=True).
    emailed = False
    if decision.get("should_email"):
        emailed = await send_alert_email(
            session_name=session["name"],
            transcript=sentence,
            severity=decision["severity"],
            reason=decision["reason"],
            language=decision["language"],
            timestamp=timestamp.isoformat(),
        )

    return transcript_id, timestamp, emailed


@router.post("", response_model=AnalyzeResponse)
async def analyze(
    payload: AnalyzeRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Moderate a single text utterance (context-aware)."""
    session = await _get_owned_session(payload.session_id, current_user)
    context = await _recent_context(session["_id"])
    decision = await run_text_moderation(
        payload.sentence, recent_utterances=context, language_hint=session.get("language")
    )
    _, timestamp, _ = await _persist_decision(
        session, current_user, payload.sentence, decision
    )
    return AnalyzeResponse(
        flagged=decision["flag"],
        severity=decision["severity"],
        reason=decision["reason"],
        sentence=payload.sentence,
        timestamp=timestamp,
    )


@router.post("/audio", response_model=AudioAnalyzeResponse)
async def analyze_audio_endpoint(
    session_id: str = Form(...),
    audio: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Transcribe + moderate an audio chunk (e.g. a teacher's video in another tab)."""
    session = await _get_owned_session(session_id, current_user)

    audio_bytes = await audio.read()
    mime_type = audio.content_type or "audio/webm"
    context = await _recent_context(session["_id"])
    decision = await run_audio_moderation(
        audio_bytes,
        mime_type=mime_type,
        recent_utterances=context,
        language_hint=session.get("language"),
    )

    transcript_text = (decision.get("transcript") or "").strip()
    timestamp = datetime.utcnow()

    # Silent / unintelligible chunk -> don't store an empty line.
    if not transcript_text:
        return AudioAnalyzeResponse(
            transcript="",
            language=decision.get("language"),
            flagged=False,
            severity=None,
            reason=None,
            timestamp=timestamp,
            emailed=False,
        )

    _, timestamp, emailed = await _persist_decision(
        session, current_user, transcript_text, decision
    )
    return AudioAnalyzeResponse(
        transcript=transcript_text,
        language=decision.get("language"),
        flagged=decision["flag"],
        severity=decision["severity"],
        reason=decision["reason"],
        timestamp=timestamp,
        emailed=emailed,
    )
