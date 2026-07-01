"""
Structured JSON logging for ClassGuard AI.

Emits one JSON object per log line so logs are machine-parseable by aggregators
(CloudWatch, Loki, Datadog, etc.). Call configure_logging() once at startup.
"""

import json
import logging
import sys
from datetime import datetime

from core.config import settings


class JsonFormatter(logging.Formatter):
    """Render log records as single-line JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Attach any structured extras passed via logger.info(..., extra={...}).
        for key, value in getattr(record, "__dict__", {}).items():
            if key in ("extra_fields",) and isinstance(value, dict):
                payload.update(value)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    """Configure root logging once, idempotently."""
    root = logging.getLogger()
    if getattr(root, "_classguard_configured", False):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
    root.setLevel(settings.LOG_LEVEL.upper())
    root._classguard_configured = True  # type: ignore[attr-defined]


def get_logger(name: str) -> logging.Logger:
    """Return a named logger (configures logging on first use)."""
    configure_logging()
    return logging.getLogger(name)


def log_event(logger: logging.Logger, level: str, message: str, **fields) -> None:
    """Log a message with structured extra fields."""
    logger.log(
        getattr(logging, level.upper(), logging.INFO),
        message,
        extra={"extra_fields": fields},
    )
