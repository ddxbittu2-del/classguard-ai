"""
Session routes: start, end, list, and retrieve detailed session data
(MongoDB-backed).
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status

from auth import get_current_user
from database import sessions_collection, transcripts_collection
from models import session_helper, transcript_helper
from schemas import (
    SessionDetailResponse,
    SessionEndRequest,
    SessionEndResponse,
    SessionStartRequest,
    SessionStartResponse,
    SessionSummary,
    TranscriptOut,
)

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.post(
    "/start",
    response_model=SessionStartResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_session(
    payload: SessionStartRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Create and start a new monitoring session for the current user."""
    started_at = datetime.utcnow()
    session_id = str(uuid.uuid4())

    await sessions_collection.insert_one(
        {
            "_id": session_id,  # UUID string used directly as the document id
            "user_id": current_user["id"],
            "name": payload.name,
            "language": payload.language,
            "started_at": started_at,
            "ended_at": None,
            "total_sentences": 0,
            "total_flags": 0,
        }
    )

    return SessionStartResponse(
        session_id=session_id,
        name=payload.name,
        started_at=started_at,
    )


@router.post("/end", response_model=SessionEndResponse)
async def end_session(
    payload: SessionEndRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """End a session by setting its ended_at timestamp and return a summary."""
    session = await sessions_collection.find_one(
        {"_id": payload.session_id, "user_id": current_user["id"]}
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    # Only set ended_at if the session is still active.
    if session.get("ended_at") is None:
        ended_at = datetime.utcnow()
        await sessions_collection.update_one(
            {"_id": session["_id"]}, {"$set": {"ended_at": ended_at}}
        )
    else:
        ended_at = session["ended_at"]

    duration_seconds = (ended_at - session["started_at"]).total_seconds()

    return SessionEndResponse(
        session_id=session["_id"],
        duration_seconds=duration_seconds,
        total_sentences=session.get("total_sentences", 0),
        total_flags=session.get("total_flags", 0),
    )


@router.get("", response_model=List[SessionSummary])
async def list_sessions(
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Return all sessions for the current user, newest first."""
    cursor = sessions_collection.find({"user_id": current_user["id"]}).sort(
        "started_at", -1
    )
    sessions = await cursor.to_list(length=None)
    return [SessionSummary(**session_helper(doc)) for doc in sessions]


@router.get("/{session_id}", response_model=SessionDetailResponse)
async def get_session(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Return full detail for a session, including all transcript lines."""
    session = await sessions_collection.find_one(
        {"_id": session_id, "user_id": current_user["id"]}
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    cursor = transcripts_collection.find({"session_id": session_id}).sort(
        "timestamp", 1
    )
    transcripts = await cursor.to_list(length=None)

    return SessionDetailResponse(
        session=SessionSummary(**session_helper(session)),
        transcripts=[TranscriptOut(**transcript_helper(t)) for t in transcripts],
    )
