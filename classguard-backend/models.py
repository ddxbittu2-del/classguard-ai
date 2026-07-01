"""
Document helpers for ClassGuard AI's MongoDB collections.

MongoDB is schemaless, so instead of ORM classes this module documents the
shape of each collection's documents and provides serializer helpers that
convert raw Mongo documents (with ObjectId / `_id`) into plain dicts with
JSON-friendly string ids.

Collections & document shapes
-----------------------------
users:
    _id              ObjectId        -> exposed as "id" (string)
    name             str
    email            str             (unique index)
    hashed_password  str
    created_at       datetime

sessions:
    _id              str (UUID4)     -> exposed as "id" / used as session_id
    user_id          str             (string form of the owning user's _id)
    name             str
    language         str
    started_at       datetime
    ended_at         datetime | None
    total_sentences  int
    total_flags      int

transcripts:
    _id              ObjectId        -> exposed as "id" (string)
    session_id       str             (the session's UUID)
    sentence         str
    timestamp        datetime
    flagged          bool
    severity         str | None      ("high" / "medium" / "low")
    reason           str | None
"""

from typing import Any, Dict


def user_helper(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize a `users` document to a dict with a string id."""
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "email": doc["email"],
        "created_at": doc.get("created_at"),
    }


def session_helper(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize a `sessions` document to a dict (its _id is already the UUID)."""
    return {
        "id": doc["_id"],
        "user_id": doc["user_id"],
        "name": doc["name"],
        "language": doc.get("language"),
        "started_at": doc["started_at"],
        "ended_at": doc.get("ended_at"),
        "total_sentences": doc.get("total_sentences", 0),
        "total_flags": doc.get("total_flags", 0),
    }


def transcript_helper(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize a `transcripts` document to a dict with a string id."""
    return {
        "id": str(doc["_id"]),
        "session_id": doc["session_id"],
        "sentence": doc["sentence"],
        "timestamp": doc["timestamp"],
        "flagged": doc["flagged"],
        "severity": doc.get("severity"),
        "reason": doc.get("reason"),
        # Enterprise moderation fields (present on items scored by the pipeline).
        "categories": doc.get("categories", []),
        "confidence": doc.get("confidence"),
        "recommended_action": doc.get("recommended_action"),
        "review_status": doc.get("review_status"),
        "uncertain": doc.get("uncertain", False),
        "language": doc.get("language"),
        "target": doc.get("target"),
        "educational_context": doc.get("educational_context", False),
        "is_quote": doc.get("is_quote", False),
        "prompt_version": doc.get("prompt_version"),
    }


def audit_helper(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize an `audit_logs` document to a dict with a string id."""
    return {
        "id": str(doc["_id"]),
        "user_id": doc.get("user_id"),
        "session_id": doc.get("session_id"),
        "transcript_id": doc.get("transcript_id"),
        "action": doc.get("action"),
        "actor": doc.get("actor"),
        "details": doc.get("details"),
        "timestamp": doc.get("timestamp"),
    }
