"""Admin token check and signed, expiring, single-use email action links.

An action link carries: action, project id, exact version, a random nonce and an
expiry, signed with HMAC-SHA256 (APP_SECRET_KEY). It works only if:
  * the signature is valid and it has not expired,
  * its nonce was issued by this app (row in action_tokens) and was never used,
  * the action/project/version in the link match that row,
  * the version is still the CURRENT version (checked by the caller).
Use is atomic (conditional UPDATE), so two clicks cannot both succeed.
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

from fastapi import Header, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import ActionToken
from app.settings import EnvSettings

# action -> (gate, decision)
ACTIONS: dict[str, tuple[str, str]] = {
    "select_topic": ("TOPIC", "SELECTED"),
    "approve_script": ("SCRIPT", "APPROVED"),
    "request_script_changes": ("SCRIPT", "CHANGES_REQUESTED"),
    "approve_final": ("FINAL", "APPROVED"),
    "request_final_changes": ("FINAL", "CHANGES_REQUESTED"),
    "reject_final": ("FINAL", "REJECTED"),
}


class TokenError(Exception):
    pass


@dataclass(frozen=True)
class ActionClaims:
    action: str
    project_id: int
    version: str
    nonce: str
    expires_at: int


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _key(env: EnvSettings) -> bytes:
    if not env.action_links_enabled:
        raise TokenError("APP_SECRET_KEY is not set (needs at least 32 characters); email action links are disabled.")
    return env.app_secret_key.get_secret_value().encode()


def _sign(env: EnvSettings, body: str) -> str:
    return _b64(hmac.new(_key(env), body.encode(), hashlib.sha256).digest())


def issue_action_token(
    session: Session, env: EnvSettings, *, action: str, project_id: int, version: str, now: Optional[float] = None
) -> str:
    if action not in ACTIONS:
        raise TokenError(f"unknown action {action!r}")
    if not version:
        raise TokenError("an action link must be bound to a version")
    now = time.time() if now is None else now
    nonce = secrets.token_urlsafe(24)
    exp = int(now + env.action_link_ttl_hours * 3600)
    payload = {"a": action, "p": project_id, "v": version, "n": nonce, "e": exp}
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    token = f"{body}.{_sign(env, body)}"
    session.add(ActionToken(nonce=nonce, project_id=project_id, action=action, bound_version=version, expires_at=exp))
    session.flush()
    return token


def decode_action_token(session: Session, env: EnvSettings, token: str, now: Optional[float] = None) -> ActionClaims:
    """Validate signature, expiry, issuance and unused status. Does not consume."""
    now = time.time() if now is None else now
    try:
        body, sig = token.split(".", 1)
    except ValueError as exc:
        raise TokenError("This link is malformed.") from exc
    if not hmac.compare_digest(sig, _sign(env, body)):
        raise TokenError("This link's signature is invalid.")
    try:
        p = json.loads(_unb64(body))
        claims = ActionClaims(str(p["a"]), int(p["p"]), str(p["v"]), str(p["n"]), int(p["e"]))
    except Exception as exc:  # noqa: BLE001
        raise TokenError("This link is malformed.") from exc
    if claims.expires_at < now:
        raise TokenError("This link has expired. An expired link is never treated as approval.")
    row = session.execute(select(ActionToken).where(ActionToken.nonce == claims.nonce)).scalar_one_or_none()
    if row is None:
        raise TokenError("This link was not issued by this studio.")
    if (row.action, row.project_id, row.bound_version) != (claims.action, claims.project_id, claims.version):
        raise TokenError("This link does not match what was issued.")
    if row.used_at is not None:
        raise TokenError("This link has already been used. Each link works only once.")
    return claims


def consume_action_token(session: Session, claims: ActionClaims, now: Optional[float] = None) -> None:
    """Atomically mark the nonce used. Raises if someone else used it first."""
    now = int(time.time() if now is None else now)
    res = session.execute(
        update(ActionToken)
        .where(ActionToken.nonce == claims.nonce, ActionToken.used_at.is_(None))
        .values(used_at=now)
    )
    if res.rowcount != 1:
        raise TokenError("This link has already been used. Each link works only once.")


# --- admin token ---------------------------------------------------------------


def require_admin(request: Request, x_admin_token: Optional[str] = Header(default=None)) -> str:
    """Every request that changes something must send the X-Admin-Token header.
    A custom header also forces a CORS preflight, so other websites cannot fire it."""
    env: EnvSettings = request.app.state.env
    if not env.admin_enabled:
        raise HTTPException(503, "ADMIN_TOKEN is not set in .env (needs at least 24 characters). Changes are disabled.")
    if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), env.admin_token.get_secret_value().encode()):
        raise HTTPException(401, "Missing or wrong X-Admin-Token header.")
    return "owner"
