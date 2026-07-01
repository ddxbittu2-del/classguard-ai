"""
Moderator routes — human-in-the-loop review queue, audit trail, analytics, and a
full-schema moderation endpoint.

These power the moderator dashboard:
  POST /moderation/moderate                  -> moderate text, return full schema
  GET  /moderation/review?status=pending     -> review queue
  POST /moderation/review/{id}/resolve       -> approve / dismiss / escalate
  GET  /moderation/audit                      -> audit log
  GET  /moderation/analytics                  -> aggregate analytics
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from auth import get_current_user
from database import (
    audit_logs_collection,
    sessions_collection,
    transcripts_collection,
)
from models import audit_helper, transcript_helper
from routes.analyze_routes import _get_owned_session, _persist_decision, _recent_context
from schemas import (
    AnalyticsResponse,
    AuditEntry,
    ModerateRequest,
    ModerationResult,
    ResolveRequest,
    ReviewItem,
)
from services.moderation_pipeline import run_text_moderation

router = APIRouter(prefix="/moderation", tags=["Moderation"])

_VALID_RESOLVE_ACTIONS = {"approve", "dismiss", "escalate"}


@router.post("/moderate", response_model=ModerationResult)
async def moderate_text(
    payload: ModerateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Moderate a text utterance and return the full enterprise schema."""
    session = await _get_owned_session(payload.session_id, current_user)
    context = await _recent_context(session["_id"])
    decision = await run_text_moderation(
        payload.sentence,
        recent_utterances=context,
        language_hint=payload.language or session.get("language"),
    )
    transcript_id, timestamp, emailed = await _persist_decision(
        session, current_user, payload.sentence, decision
    )
    return ModerationResult(
        transcript_id=transcript_id,
        sentence=payload.sentence,
        flag=decision["flag"],
        severity=decision["severity"],
        categories=decision["categories"],
        confidence=decision["confidence"],
        reason=decision["reason"],
        recommended_action=decision["recommended_action"],
        language=decision["language"],
        target=decision["target"],
        educational_context=decision["educational_context"],
        is_quote=decision["is_quote"],
        uncertain=decision["uncertain"],
        review_status=decision["review_status"],
        emailed=emailed,
        prompt_version=decision.get("prompt_version"),
        timestamp=timestamp,
    )


@router.get("/review", response_model=List[ReviewItem])
async def review_queue(
    status_filter: str = Query("pending", alias="status"),
    limit: int = Query(100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Return flagged items for the current user filtered by review status."""
    query: Dict[str, Any] = {"user_id": current_user["id"], "flagged": True}
    if status_filter and status_filter != "all":
        query["review_status"] = status_filter

    cursor = transcripts_collection.find(query).sort("timestamp", -1).limit(limit)
    docs = await cursor.to_list(length=limit)

    # Map session ids -> names for display.
    session_ids = list({d["session_id"] for d in docs})
    sessions = await sessions_collection.find(
        {"_id": {"$in": session_ids}}
    ).to_list(length=len(session_ids))
    names = {s["_id"]: s["name"] for s in sessions}

    items = []
    for d in docs:
        t = transcript_helper(d)
        items.append(
            ReviewItem(
                id=t["id"],
                session_id=t["session_id"],
                session_name=names.get(t["session_id"]),
                sentence=t["sentence"],
                severity=t["severity"],
                categories=t["categories"],
                confidence=t["confidence"],
                reason=t["reason"],
                recommended_action=t["recommended_action"],
                review_status=t["review_status"],
                uncertain=t["uncertain"],
                language=t["language"],
                target=t["target"],
                timestamp=t["timestamp"],
            )
        )
    return items


@router.post("/review/{transcript_id}/resolve")
async def resolve_review(
    transcript_id: str,
    payload: ResolveRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Resolve a review-queue item (approve = confirmed violation, dismiss = false positive)."""
    if payload.action not in _VALID_RESOLVE_ACTIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"action must be one of {sorted(_VALID_RESOLVE_ACTIONS)}",
        )
    try:
        oid = ObjectId(transcript_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    doc = await transcripts_collection.find_one(
        {"_id": oid, "user_id": current_user["id"]}
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    new_status = {
        "approve": "confirmed",
        "dismiss": "dismissed",
        "escalate": "escalated",
    }[payload.action]

    now = datetime.utcnow()
    await transcripts_collection.update_one(
        {"_id": oid},
        {"$set": {"review_status": new_status, "resolved_at": now}},
    )
    await audit_logs_collection.insert_one(
        {
            "user_id": current_user["id"],
            "session_id": doc["session_id"],
            "transcript_id": transcript_id,
            "action": f"review_{payload.action}",
            "actor": current_user.get("email", "moderator"),
            "details": payload.note,
            "timestamp": now,
        }
    )
    return {"transcript_id": transcript_id, "review_status": new_status}


@router.get("/audit", response_model=List[AuditEntry])
async def audit_log(
    limit: int = Query(200, ge=1, le=1000),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Return the audit trail (system detections + moderator actions)."""
    cursor = (
        audit_logs_collection.find({"user_id": current_user["id"]})
        .sort("timestamp", -1)
        .limit(limit)
    )
    docs = await cursor.to_list(length=limit)
    return [AuditEntry(**audit_helper(d)) for d in docs]


@router.get("/analytics", response_model=AnalyticsResponse)
async def analytics(
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Aggregate moderation analytics for the current user."""
    uid = current_user["id"]

    total_sessions = await sessions_collection.count_documents({"user_id": uid})
    total_utterances = await transcripts_collection.count_documents({"user_id": uid})
    total_flags = await transcripts_collection.count_documents(
        {"user_id": uid, "flagged": True}
    )
    pending_review = await transcripts_collection.count_documents(
        {"user_id": uid, "flagged": True, "review_status": "pending"}
    )

    async def _group(field: str, match: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
        pipeline = [
            {"$match": {"user_id": uid, **(match or {})}},
            {"$group": {"_id": f"${field}", "count": {"$sum": 1}}},
        ]
        out: Dict[str, int] = {}
        async for row in transcripts_collection.aggregate(pipeline):
            key = row["_id"]
            if key is None:
                continue
            out[str(key)] = row["count"]
        return out

    by_severity = await _group("severity", {"flagged": True})
    by_language = await _group("language")

    # Categories require unwinding the array.
    cat_pipeline = [
        {"$match": {"user_id": uid, "flagged": True}},
        {"$unwind": "$categories"},
        {"$group": {"_id": "$categories", "count": {"$sum": 1}}},
    ]
    by_category: Dict[str, int] = {}
    async for row in transcripts_collection.aggregate(cat_pipeline):
        if row["_id"]:
            by_category[str(row["_id"])] = row["count"]

    flag_rate = round(total_flags / total_utterances, 4) if total_utterances else 0.0

    return AnalyticsResponse(
        total_sessions=total_sessions,
        total_utterances=total_utterances,
        total_flags=total_flags,
        flag_rate=flag_rate,
        pending_review=pending_review,
        by_severity=by_severity,
        by_category=by_category,
        by_language=by_language,
    )
