import json
import logging

import pytest

from backend.app.core import security
from backend.app.core.logging_config import JsonFormatter, REDACTED, redact_obj
from backend.app.core.security import TokenError, issue_action_token, verify_action_token


def test_roundtrip_bound_to_action_object_version():
    t = issue_action_token("approve_video", "ASTRA-001", version="sha-abc")
    claims = verify_action_token(t, "approve_video", "ASTRA-001", version="sha-abc")
    assert claims.object_id == "ASTRA-001" and claims.nonce


@pytest.mark.parametrize("action,obj,version,msg", [
    ("reject_video", "ASTRA-001", "sha-abc", "not valid"),
    ("approve_video", "ASTRA-002", "sha-abc", "not valid"),
    ("approve_video", "ASTRA-001", "sha-OTHER", "different version"),
])
def test_wrong_binding_rejected(action, obj, version, msg):
    t = issue_action_token("approve_video", "ASTRA-001", version="sha-abc")
    with pytest.raises(TokenError, match=msg):
        verify_action_token(t, action, obj, version=version)


def test_expired_token_rejected():
    t = issue_action_token("select_topic", "T1", ttl_seconds=10, now=1000)
    with pytest.raises(TokenError, match="expired"):
        verify_action_token(t, "select_topic", "T1", now=2000)


def test_tampered_token_rejected():
    t = issue_action_token("select_topic", "T1")
    body, sig = t.split(".")
    with pytest.raises(TokenError, match="signature"):
        verify_action_token(body[:-2] + "AA." + sig, "select_topic", "T1")


def test_old_forgeable_scheme_no_longer_accepted():
    import hashlib, time
    forged = hashlib.sha256(f"approve_video:ASTRA-001:{int(time.time() // 86400)}:secret_salt".encode()).hexdigest()[:16]
    with pytest.raises(TokenError):
        verify_action_token(forged, "approve_video", "ASTRA-001")


def test_tokens_disabled_without_secret(monkeypatch):
    from pydantic import SecretStr
    monkeypatch.setattr(security.settings, "APP_SECRET_KEY", SecretStr("short"))
    with pytest.raises(TokenError, match="APP_SECRET_KEY"):
        issue_action_token("select_topic", "T1")


def test_log_redaction_of_secrets_and_sensitive_keys():
    rec = logging.LogRecord("t", logging.INFO, __file__, 1,
                            "admin token is test-admin-token and google 1//0gABCDEFGHIJKLMNOPQRSTUVWXYZ", None, None)
    rec.ctx = {"refresh_token": "abc", "nested": {"password": "p"}, "ok": "visible"}
    out = json.loads(JsonFormatter().format(rec))
    assert "test-admin-token" not in out["msg"] and "1//0gABC" not in out["msg"]
    assert out["ctx"]["refresh_token"] == REDACTED
    assert out["ctx"]["nested"]["password"] == REDACTED
    assert out["ctx"]["ok"] == "visible"
    assert redact_obj(["Bearer abcdefghijklmnop"]) == [REDACTED]
