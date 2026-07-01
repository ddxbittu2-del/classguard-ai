"""
Central configuration for ClassGuard AI.

All tunables (model, thresholds, context window, etc.) live here and are
overridable via environment variables, so behaviour can change per environment
without code edits.
"""

import os

from dotenv import load_dotenv

load_dotenv()


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class Settings:
    """Application settings, populated from the environment."""

    # --- Secrets / connections ---
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "change_me_in_production")
    MONGODB_URL: str = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    DB_NAME: str = os.getenv("DB_NAME", "classguard")
    FORMSPREE_URL: str = os.getenv("FORMSPREE_URL", "")

    # --- Models ---
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct")
    GROQ_TRANSCRIBE_MODEL: str = os.getenv("GROQ_TRANSCRIBE_MODEL", "whisper-large-v3")

    # Provider failover order. First provider with available quota serves the
    # request; on 429/error the router falls through to the next.
    LLM_PROVIDER_ORDER = [
        p.strip().lower()
        for p in os.getenv("LLM_PROVIDER_ORDER", "gemini,groq,openrouter").split(",")
        if p.strip()
    ]

    # --- Moderation pipeline tunables ---
    # Number of prior utterances fed to the model as context.
    CONTEXT_WINDOW: int = _get_int("CONTEXT_WINDOW", 5)
    # Below this confidence a flagged item is treated as "uncertain" -> human review.
    REVIEW_CONFIDENCE_THRESHOLD: float = _get_float("REVIEW_CONFIDENCE_THRESHOLD", 0.75)
    # Below this confidence, even SAFE-leaning low-severity items are logged for review.
    LOW_CONFIDENCE_FLOOR: float = _get_float("LOW_CONFIDENCE_FLOOR", 0.45)
    # Severities at/above this always notify + escalate regardless of confidence.
    ESCALATE_SEVERITIES = {"HIGH", "CRITICAL"}
    # Send an email alert when an item is confirmed flagged at/above this severity.
    EMAIL_MIN_SEVERITY: str = os.getenv("EMAIL_MIN_SEVERITY", "HIGH")

    # --- Logging ---
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()
