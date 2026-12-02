"""Structured JSON logging with secret redaction.

Redacts (a) any configured secret value appearing anywhere in a message and
(b) values of keys that look sensitive (token, secret, password, key,
authorization, refresh) inside `extra={"ctx": {...}}` dictionaries.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

from backend.app.core.config import settings

REDACTED = "***REDACTED***"
SENSITIVE_KEY = re.compile(r"(token|secret|password|passwd|api[_-]?key|authorization|refresh|cookie)", re.I)
# Common credential shapes: Google OAuth refresh tokens, bearer tokens.
SENSITIVE_PATTERNS = [
    re.compile(r"1//[0-9A-Za-z_\-]{20,}"),
    re.compile(r"ya29\.[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?i)bearer\s+[0-9A-Za-z._\-]{10,}"),
]


def redact_text(text: str) -> str:
    for secret in settings.secret_values():
        if len(secret) >= 6:
            text = text.replace(secret, REDACTED)
    for pat in SENSITIVE_PATTERNS:
        text = pat.sub(REDACTED, text)
    return text


def redact_obj(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: (REDACTED if SENSITIVE_KEY.search(str(k)) else redact_obj(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact_obj(v) for v in obj]
    if isinstance(obj, str):
        return redact_text(obj)
    return obj


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_text(record.getMessage()),
        }
        ctx = getattr(record, "ctx", None)
        if ctx:
            entry["ctx"] = redact_obj(ctx)
        if record.exc_info:
            entry["exc"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False, default=str)


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact_text(super().format(record))


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        JsonFormatter() if settings.LOG_JSON
        else RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(settings.LOG_LEVEL.upper())
