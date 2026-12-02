"""Security primitives.

* Signed, expiring, single-use action tokens (HMAC-SHA256) for email /
  WhatsApp review links. Each token is bound to an action, an object id and
  (for approvals) the exact object version/hash, so it cannot be replayed or
  reused against a different video or project.
* `require_admin` FastAPI dependency: every state-changing API call must carry
  the `X-Studio-Token` header. A custom header forces a CORS preflight, so
  other websites open in the user's browser cannot trigger actions on
  localhost.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import Header, HTTPException

from backend.app.core.config import settings

MIN_SECRET_LEN = 32


class TokenError(Exception):
    """Raised when an action token is invalid, expired, replayed or mis-bound."""


def _secret() -> bytes:
    key = settings.APP_SECRET_KEY.get_secret_value()
    if len(key) < MIN_SECRET_LEN:
        raise TokenError(
            "APP_SECRET_KEY is not configured (needs >= 32 chars). "
            "Action tokens are disabled until it is set in .env."
        )
    return key.encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


@dataclass(frozen=True)
class ActionClaims:
    action: str
    object_id: str
    version: str
    reviewer: str
    nonce: str
    expires_at: int


def issue_action_token(
    action: str,
    object_id: str,
    version: str = "",
    reviewer: str = "",
    ttl_seconds: Optional[int] = None,
    now: Optional[float] = None,
) -> str:
    """Create a signed token. `version` should be the exact script version id
    or video SHA-256 the reviewer is approving."""
    now = time.time() if now is None else now
    ttl = ttl_seconds if ttl_seconds is not None else settings.ACTION_TOKEN_TTL_HOURS * 3600
    payload = {
        "a": action,
        "o": object_id,
        "v": version,
        "r": reviewer,
        "n": secrets.token_urlsafe(12),
        "e": int(now + ttl),
    }
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    sig = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_action_token(
    token: str,
    action: str,
    object_id: str,
    version: Optional[str] = None,
    now: Optional[float] = None,
) -> ActionClaims:
    """Validate signature, expiry and binding. Does NOT consume the nonce;
    callers must call `NonceStore.consume` (DB-backed) to prevent replay."""
    now = time.time() if now is None else now
    try:
        body, sig = token.split(".", 1)
    except ValueError as exc:
        raise TokenError("Malformed token") from exc
    expected = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise TokenError("Bad signature")
    try:
        p = json.loads(_unb64(body))
    except Exception as exc:  # noqa: BLE001
        raise TokenError("Malformed payload") from exc
    if p.get("e", 0) < now:
        raise TokenError("Token expired")
    if p.get("a") != action or p.get("o") != object_id:
        raise TokenError("Token not valid for this action/object")
    if version is not None and p.get("v") != version:
        raise TokenError("Token was issued for a different version; approval is stale")
    return ActionClaims(p["a"], p["o"], p.get("v", ""), p.get("r", ""), p["n"], p["e"])


async def require_admin(x_studio_token: Optional[str] = Header(default=None)) -> str:
    """Dependency for state-changing endpoints."""
    configured = settings.STUDIO_ADMIN_TOKEN.get_secret_value()
    if not configured:
        raise HTTPException(
            status_code=503,
            detail="STUDIO_ADMIN_TOKEN is not configured. Set it in .env to enable state-changing actions.",
        )
    if not x_studio_token or not hmac.compare_digest(x_studio_token, configured):
        raise HTTPException(status_code=401, detail="Missing or invalid X-Studio-Token header.")
    return "studio-admin"
