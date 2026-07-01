"""
Notification service for ClassGuard AI.

Sends an email alert via Formspree whenever Gemini flags a teacher statement
as controversial/abusive. Fails soft: a notification problem must never break
the analysis request.
"""

import os
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

FORMSPREE_URL = os.getenv("FORMSPREE_URL", "")
NOTIFY_TIMEOUT = 15.0


async def send_alert_email(
    *,
    session_name: str,
    transcript: str,
    severity: str,
    reason: Optional[str],
    language: Optional[str],
    timestamp: str,
) -> bool:
    """
    POST a flagged-statement alert to Formspree.

    Returns True on success, False on any failure (logged, never raised).
    """
    if not FORMSPREE_URL:
        print("[notify] FORMSPREE_URL not configured; skipping email alert.")
        return False

    message = (
        f"⚠️ ClassGuard AI flagged a statement during '{session_name}'.\n\n"
        f'Statement: "{transcript}"\n'
        f"Severity:  {severity}\n"
        f"Reason:    {reason or 'N/A'}\n"
        f"Language:  {language or 'N/A'}\n"
        f"Time (UTC): {timestamp}"
    )

    payload = {
        # `_subject` sets the email subject line in Formspree.
        "_subject": f"[ClassGuard AI] {severity.upper()} alert in '{session_name}'",
        "session": session_name,
        "statement": transcript,
        "severity": severity,
        "reason": reason or "N/A",
        "language": language or "N/A",
        "time_utc": timestamp,
        "message": message,
    }

    try:
        async with httpx.AsyncClient(timeout=NOTIFY_TIMEOUT) as client:
            response = await client.post(
                FORMSPREE_URL,
                json=payload,
                headers={"Accept": "application/json"},
            )
        if response.status_code in (200, 201):
            return True
        print(f"[notify] Formspree returned {response.status_code}: {response.text[:300]}")
        return False
    except Exception as exc:  # noqa: BLE001
        print(f"[notify] Formspree request failed: {exc}")
        return False
