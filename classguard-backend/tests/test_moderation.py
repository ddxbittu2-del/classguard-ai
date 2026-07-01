"""
Offline unit tests for the moderation core (no network / DB required).

Covers the deterministic, safety-critical logic:
  - response normalization (flag/severity consistency, category filtering, clamps)
  - policy decisions (auto-clear vs human review, email gating, escalation)
  - context windowing and multi-stage verification merge
  - prompt assembly
"""

from core.config import settings
from prompts.moderation import (
    CATEGORIES,
    PROMPT_VERSION,
    SEVERITIES,
    build_moderation_prompt,
)
from services.gemini_service import _normalize_moderation
from services.moderation_pipeline import (
    _merge_verifications,
    _needs_verification,
    apply_policy,
    build_context,
)


# --------------------------- normalization --------------------------- #
def test_safe_forces_flag_false():
    out = _normalize_moderation({"flag": True, "severity": "SAFE"})
    assert out["flag"] is False
    assert out["categories"] == []


def test_flag_without_severity_defaults_medium():
    out = _normalize_moderation({"flag": True})
    assert out["severity"] == "MEDIUM"
    assert out["flag"] is True


def test_severity_uppercased_and_validated():
    out = _normalize_moderation({"flag": True, "severity": "high"})
    assert out["severity"] == "HIGH"


def test_categories_canonicalized_and_confidence_clamped():
    out = _normalize_moderation(
        {"flag": True, "severity": "HIGH", "categories": ["caste discrimination"], "confidence": 1.7}
    )
    assert "Caste discrimination" in out["categories"]
    assert out["confidence"] == 1.0


def test_invalid_target_becomes_none():
    out = _normalize_moderation({"flag": True, "severity": "LOW", "target": "teacher"})
    assert out["target"] == "none"


# ------------------------------ policy ------------------------------- #
def test_safe_is_auto_cleared():
    d = apply_policy(_normalize_moderation({"flag": False, "severity": "SAFE", "confidence": 0.9}))
    assert d["requires_review"] is False
    assert d["review_status"] == "auto_cleared"
    assert d["should_email"] is False


def test_confident_high_goes_to_priority_review_and_emails():
    d = apply_policy(
        _normalize_moderation({"flag": True, "severity": "HIGH", "confidence": 0.92})
    )
    assert d["requires_review"] is True
    assert d["review_status"] == "pending"
    assert d["uncertain"] is False
    assert d["recommended_action"] == "Queue for human review (priority)"
    assert d["should_email"] is True


def test_uncertain_high_is_review_but_no_email():
    d = apply_policy(
        _normalize_moderation({"flag": True, "severity": "HIGH", "confidence": 0.5})
    )
    assert d["uncertain"] is True
    assert d["recommended_action"] == "Queue for human review"
    assert d["should_email"] is False  # below the confidence threshold


def test_critical_escalates_and_emails_even_if_uncertain():
    d = apply_policy(
        _normalize_moderation({"flag": True, "severity": "CRITICAL", "confidence": 0.5})
    )
    # uncertain -> still review-only action label, but CRITICAL always emails.
    assert d["should_email"] is True


def test_confident_critical_escalates_immediately():
    d = apply_policy(
        _normalize_moderation({"flag": True, "severity": "CRITICAL", "confidence": 0.95})
    )
    assert d["recommended_action"] == "Escalate immediately"


# --------------------------- context window -------------------------- #
def test_build_context_respects_window():
    utterances = [f"u{i}" for i in range(20)]
    ctx = build_context(utterances)
    assert len(ctx) == settings.CONTEXT_WINDOW
    assert ctx[-1] == "u19"  # newest preserved


def test_build_context_drops_empties():
    assert build_context(["a", "", "  ", "b"]) == ["a", "b"]


# ----------------------- verification merge -------------------------- #
def test_needs_verification_only_for_borderline_high():
    borderline = _normalize_moderation({"flag": True, "severity": "HIGH", "confidence": 0.6})
    confident = _normalize_moderation({"flag": True, "severity": "HIGH", "confidence": 0.95})
    assert _needs_verification(borderline) is True
    assert _needs_verification(confident) is False


def test_merge_agreement_boosts_confidence():
    a = _normalize_moderation({"flag": True, "severity": "HIGH", "confidence": 0.6})
    b = _normalize_moderation({"flag": True, "severity": "HIGH", "confidence": 0.65})
    merged = _merge_verifications(a, b)
    assert merged["confidence"] > 0.65


# ------------------------------ prompt ------------------------------- #
def test_prompt_contains_utterance_and_context():
    p = build_moderation_prompt("you are useless", context=["earlier line"])
    assert "you are useless" in p
    assert "earlier line" in p
    assert "RAW JSON" in p


def test_constants_are_well_formed():
    assert PROMPT_VERSION
    assert SEVERITIES[0] == "SAFE" and SEVERITIES[-1] == "CRITICAL"
    assert "Caste discrimination" in CATEGORIES
