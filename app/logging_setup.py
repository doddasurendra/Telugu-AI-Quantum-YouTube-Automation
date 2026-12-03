"""Structured JSON logging that hides secrets automatically.

Redacts (a) every secret value configured in .env wherever it appears in a
message, (b) values of dict keys that look sensitive inside ``extra={"ctx": {...}}``
and (c) common credential shapes (Google OAuth tokens, bearer tokens, API keys).
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

REDACTED = "***REDACTED***"
SENSITIVE_KEY = re.compile(r"(token|secret|password|passwd|api[_-]?key|authorization|refresh|cookie)", re.I)
SENSITIVE_PATTERNS = [
    re.compile(r"1//[0-9A-Za-z_\-]{20,}"),  # Google refresh token
    re.compile(r"ya29\.[0-9A-Za-z_\-]{20,}"),  # Google access token
    re.compile(r"(?i)bearer\s+[0-9A-Za-z._\-]{10,}"),
    re.compile(r"sk-ant-[0-9A-Za-z_\-]{10,}"),  # Anthropic key
]

_secrets: list[str] = []


def register_secrets(values: list[str]) -> None:
    _secrets[:] = sorted({v for v in values if len(v) >= 6}, key=len, reverse=True)


def redact_text(text: str) -> str:
    for secret in _secrets:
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
        entry: dict[str, Any] = {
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


class RedactingTextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact_text(super().format(record))


def configure_logging(secret_values: list[str], level: str = "INFO", as_json: bool = True) -> None:
    register_secrets(secret_values)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        JsonFormatter() if as_json else RedactingTextFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # uvicorn installs its own handlers; route them through ours so they are redacted too.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers[:] = []
        lg.propagate = True
