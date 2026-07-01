"""
Pydantic schemas for request validation and response serialization.

These define the shape of data flowing in and out of the API and are
kept separate from the SQLAlchemy ORM models in models.py.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr


# --------------------------------------------------------------------------- #
# Auth schemas
# --------------------------------------------------------------------------- #
class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserPublic(BaseModel):
    name: str
    email: EmailStr


class RegisterResponse(BaseModel):
    message: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


# --------------------------------------------------------------------------- #
# Analyze schemas
# --------------------------------------------------------------------------- #
class AnalyzeRequest(BaseModel):
    sentence: str
    session_id: str


class AnalyzeResponse(BaseModel):
    flagged: bool
    severity: Optional[str] = None
    reason: Optional[str] = None
    sentence: str
    timestamp: datetime


class AudioAnalyzeResponse(BaseModel):
    transcript: str
    language: Optional[str] = None
    flagged: bool
    severity: Optional[str] = None
    reason: Optional[str] = None
    timestamp: datetime
    emailed: bool = False


# --------------------------------------------------------------------------- #
# Session schemas
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Enterprise moderation schemas
# --------------------------------------------------------------------------- #
class ModerateRequest(BaseModel):
    sentence: str
    session_id: str
    language: Optional[str] = None


class ModerationResult(BaseModel):
    transcript_id: Optional[str] = None
    sentence: str
    flag: bool
    severity: str
    categories: List[str] = []
    confidence: float
    reason: Optional[str] = None
    recommended_action: Optional[str] = None
    language: Optional[str] = None
    target: Optional[str] = None
    educational_context: bool = False
    is_quote: bool = False
    uncertain: bool = False
    review_status: Optional[str] = None
    emailed: bool = False
    prompt_version: Optional[str] = None
    timestamp: datetime


class ReviewItem(BaseModel):
    id: str
    session_id: str
    session_name: Optional[str] = None
    sentence: str
    severity: Optional[str] = None
    categories: List[str] = []
    confidence: Optional[float] = None
    reason: Optional[str] = None
    recommended_action: Optional[str] = None
    review_status: Optional[str] = None
    uncertain: bool = False
    language: Optional[str] = None
    target: Optional[str] = None
    timestamp: datetime


class ResolveRequest(BaseModel):
    action: str  # "approve" | "dismiss" | "escalate"
    note: Optional[str] = None


class AuditEntry(BaseModel):
    id: str
    session_id: Optional[str] = None
    transcript_id: Optional[str] = None
    action: Optional[str] = None
    actor: Optional[str] = None
    details: Optional[str] = None
    timestamp: Optional[datetime] = None


class AnalyticsResponse(BaseModel):
    total_sessions: int
    total_utterances: int
    total_flags: int
    flag_rate: float
    pending_review: int
    by_severity: dict
    by_category: dict
    by_language: dict


class SessionStartRequest(BaseModel):
    name: str
    language: str


class SessionStartResponse(BaseModel):
    session_id: str
    name: str
    started_at: datetime


class SessionEndRequest(BaseModel):
    session_id: str


class SessionEndResponse(BaseModel):
    session_id: str
    duration_seconds: float
    total_sentences: int
    total_flags: int


class SessionSummary(BaseModel):
    id: str
    name: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    total_sentences: int
    total_flags: int


class TranscriptOut(BaseModel):
    id: str
    session_id: str
    sentence: str
    timestamp: datetime
    flagged: bool
    severity: Optional[str] = None
    reason: Optional[str] = None


class SessionDetailResponse(BaseModel):
    session: SessionSummary
    transcripts: List[TranscriptOut]
