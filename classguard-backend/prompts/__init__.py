"""Prompt package — versioned, enterprise moderation prompts for ClassGuard AI."""

from prompts.moderation import (
    CATEGORIES,
    PROMPT_VERSION,
    SEVERITIES,
    build_moderation_prompt,
)

__all__ = [
    "CATEGORIES",
    "PROMPT_VERSION",
    "SEVERITIES",
    "build_moderation_prompt",
]
