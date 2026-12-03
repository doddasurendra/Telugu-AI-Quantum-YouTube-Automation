from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import time
from pathlib import Path

import pytest

from app.logging_setup import JsonFormatter, REDACTED, redact_obj, register_secrets
from app.security import TokenError, consume_action_token, decode_action_token, issue_action_token
from tests.helpers import SECRET, make_env

ROOT = Path(__file__).resolve().parents[1]


def _issue(session, env, flow, action="approve_script", version="script:v1:abc", now=None):
    return issue_action_token(session, env, action=action, project_id=flow.p.id, version=version, now=now)


def test_token_roundtrip_and_single_use(session, env, flow):
    tok = _issue(session, env, flow)
    claims = decode_action_token(session, env, tok)
    assert (claims.action, claims.project_id, claims.version) == ("approve_script", flow.p.id, "script:v1:abc")
    consume_action_token(session, claims)
    with pytest.raises(TokenError, match="already been used"):
        decode_action_token(session, env, tok)
    with pytest.raises(TokenError, match="already been used"):
        consume_action_token(session, claims)  # a racing second use loses


def test_expired_token_refused(session, env, flow):
    tok = _issue(session, env, flow, now=time.time() - 49 * 3600)
    with pytest.raises(TokenError, match="expired"):
        decode_action_token(session, env, tok)


def test_tampered_token_refused(session, env, flow):
    tok = _issue(session, env, flow)
    body, sig = tok.split(".")
    payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    payload["v"] = "script:v2:other"
    new_body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()).rstrip(b"=").decode()
    with pytest.raises(TokenError, match="signature"):
        decode_action_token(session, env, f"{new_body}.{sig}")


def test_token_signed_with_other_key_refused(session, env, flow, tmp_path):
    other = make_env(tmp_path / "other", app_secret_key="another-secret-key-0123456789abcdefXYZ")
    tok = _issue(session, other, flow)
    with pytest.raises(TokenError, match="signature"):
        decode_action_token(session, env, tok)


def test_validly_signed_but_never_issued_token_refused(session, env, flow):
    payload = {"a": "approve_final", "p": flow.p.id, "v": "x", "n": "made-up-nonce", "e": int(time.time()) + 3600}
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()).rstrip(b"=").decode()
    sig = base64.urlsafe_b64encode(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    with pytest.raises(TokenError, match="not issued"):
        decode_action_token(session, env, f"{body}.{sig}")


def test_links_disabled_without_secret_key(session, tmp_path, flow):
    env = make_env(tmp_path, app_secret_key="short")
    with pytest.raises(TokenError, match="APP_SECRET_KEY"):
        _issue(session, env, flow)


def test_link_must_be_bound_to_a_version(session, env, flow):
    with pytest.raises(TokenError, match="version"):
        _issue(session, env, flow, version="")


# --- logging --------------------------------------------------------------------------------


def test_logs_are_json_and_hide_secrets():
    register_secrets(["my-very-secret-app-password"])
    rec = logging.LogRecord("t", logging.INFO, __file__, 1, "login with my-very-secret-app-password ok", None, None)
    rec.ctx = {"api_key": "abc123456", "refresh_token": "zzz", "nested": {"Authorization": "Bearer xyz"}, "note": "token ya29.AAAAAAAAAAAAAAAAAAAAAAAAAA"}
    out = json.loads(JsonFormatter().format(rec))
    text = json.dumps(out)
    assert "my-very-secret-app-password" not in text
    assert "abc123456" not in text and "zzz" not in text and "xyz" not in text and "ya29.AAAA" not in text
    assert out["ctx"]["api_key"] == REDACTED


def test_redact_obj_keeps_harmless_values():
    assert redact_obj({"title": "AI news", "count": 3}) == {"title": "AI news", "count": 3}


# --- repository hygiene ------------------------------------------------------------------------


def test_gitignore_blocks_secrets_media_and_db():
    text = (ROOT / ".gitignore").read_text()
    for pattern in [".env", "secrets/", "data/", "*.db", "voice_samples/", "*.mp4", "*.wav", "*token*.json", "client_secret*.json"]:
        assert pattern in text.splitlines(), pattern


def test_env_example_has_no_secret_values():
    secret_names = re.compile(r"(KEY|TOKEN|PASSWORD|SECRET)", re.I)
    for line in (ROOT / ".env.example").read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        if secret_names.search(name) and name not in ("YOUTUBE_TOKEN_FILE", "ACTION_LINK_TTL_HOURS"):
            assert value == "", f"{name} must be empty in .env.example"
