"""WhatsApp Cloud API sender: honest outcomes, no token leaks, signed webhooks only."""

import hashlib
import hmac
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.adapters.whatsapp_cloud import (WhatsAppCloudClient, apply_status_webhook, normalize_recipient,
                                                 send_and_record, send_review_notice, verify_signature)
from backend.app.core.config import settings
from backend.app.db.models import Approval, Notification
from backend.app.db.session import make_engine, upgrade_to_head

TOKEN = "EAAG-super-secret-token-value"


def cfg(**over):
    base = dict(WHATSAPP_CLOUD_API_TOKEN=SecretStr(TOKEN), WHATSAPP_PHONE_NUMBER_ID="123456789012345",
                REVIEWER_WHATSAPP_NUMBER="+91 70936 40044", WHATSAPP_GRAPH_API_VERSION="v23.0",
                WHATSAPP_REVIEW_TEMPLATE_NAME="", WHATSAPP_TEMPLATE_LANGUAGE="en")
    base.update(over)
    return SimpleNamespace(**base)


class FakeResp:
    def __init__(self, code, body):
        self.status_code, self._body = code, body

    def json(self):
        return self._body


class FakePost:
    def __init__(self, resp):
        self.resp, self.calls = resp, []

    def __call__(self, url, **kw):
        self.calls.append((url, kw))
        return self.resp


@pytest.fixture()
def db(tmp_path):
    url = f"sqlite:///{(tmp_path / 'w.db').as_posix()}"
    upgrade_to_head(url)
    s = sessionmaker(bind=make_engine(url), expire_on_commit=False)()
    yield s
    s.close()


def test_normalize_recipient():
    assert normalize_recipient("+91 70936 40044") == "917093640044"
    with pytest.raises(ValueError):
        normalize_recipient("7093640044")          # no country code -> refuse, don't guess


def test_not_configured_sends_nothing(db):
    post = FakePost(FakeResp(200, {}))
    c = WhatsAppCloudClient(cfg(WHATSAPP_CLOUD_API_TOKEN=SecretStr("")), post=post)
    n = send_and_record(db, kind="CONNECTIVITY_TEST", template="hello_world", language="en_US", client=c)
    assert n.status == "NOT_CONFIGURED" and post.calls == []


def test_successful_send_is_sent_not_delivered(db):
    post = FakePost(FakeResp(200, {"messages": [{"id": "wamid.ABC"}]}))
    c = WhatsAppCloudClient(cfg(), post=post)
    n = send_and_record(db, kind="CONNECTIVITY_TEST", template="hello_world", language="en_US", client=c)
    assert n.status == "SENT" and n.provider_message_id == "wamid.ABC"
    url, kw = post.calls[0]
    assert url == "https://graph.facebook.com/v23.0/123456789012345/messages"
    assert kw["json"]["to"] == "917093640044" and kw["json"]["type"] == "template"
    assert kw["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert TOKEN not in url and TOKEN not in json.dumps(kw["json"])


def test_api_error_recorded_without_token(db):
    post = FakePost(FakeResp(401, {"error": {"message": "Invalid OAuth access token", "code": 190}}))
    n = send_and_record(db, kind="CONNECTIVITY_TEST", template="hello_world", language="en_US",
                        client=WhatsAppCloudClient(cfg(), post=post))
    assert n.status == "FAILED" and "190" in n.error and TOKEN not in n.error


def test_success_without_message_id_is_failure(db):
    n = send_and_record(db, kind="X", template="t", language="en",
                        client=WhatsAppCloudClient(cfg(), post=FakePost(FakeResp(200, {}))))
    assert n.status == "FAILED"


def test_review_notice_without_approved_template_sends_nothing(db):
    post = FakePost(FakeResp(200, {"messages": [{"id": "wamid.X"}]}))
    n = send_review_notice(db, project_id=None, object_version="v1", project_code="ASTRA-1",
                           review_url="http://x", client=WhatsAppCloudClient(cfg(), post=post))
    assert n.status == "NOT_CONFIGURED" and post.calls == []


def test_review_notice_with_template_passes_params(db):
    post = FakePost(FakeResp(200, {"messages": [{"id": "wamid.R"}]}))
    c = WhatsAppCloudClient(cfg(WHATSAPP_REVIEW_TEMPLATE_NAME="video_review"), post=post)
    n = send_review_notice(db, project_id=None, object_version="v1", project_code="ASTRA-1",
                           review_url="http://x/review", client=c)
    assert n.status == "SENT" and n.object_version == "v1" and n.kind == "FINAL_REVIEW"
    params = post.calls[0][1]["json"]["template"]["components"][0]["parameters"]
    assert [p["text"] for p in params] == ["ASTRA-1", "http://x/review"]


def _status_payload(wamid, status, **extra):
    return {"entry": [{"changes": [{"value": {"statuses": [{"id": wamid, "status": status, **extra}]}}]}]}


def test_webhook_status_moves_forward_only_and_read_is_not_approval(db):
    db.add(Notification(id="N1", channel="WHATSAPP", kind="FINAL_REVIEW", status="SENT",
                        provider_message_id="wamid.1"))
    db.flush()
    apply_status_webhook(db, _status_payload("wamid.1", "delivered"))
    assert db.get(Notification, "N1").status == "DELIVERED"
    apply_status_webhook(db, _status_payload("wamid.1", "read"))
    apply_status_webhook(db, _status_payload("wamid.1", "failed", errors=[{"code": 1, "title": "x"}]))
    assert db.get(Notification, "N1").status == "DELIVERED"        # no downgrade
    assert db.execute(select(Approval)).first() is None              # receipts never create approvals


def test_webhook_failed_and_unknown_ids(db):
    db.add(Notification(id="N2", channel="WHATSAPP", kind="X", status="SENT", provider_message_id="wamid.2"))
    db.flush()
    out = apply_status_webhook(db, _status_payload("wamid.2", "failed",
                                                   errors=[{"code": 131026, "title": "Message undeliverable"}]))
    n = db.get(Notification, "N2")
    assert n.status == "FAILED" and "131026" in n.error and out["updated"] == 1
    assert apply_status_webhook(db, _status_payload("wamid.nope", "delivered"))["ignored"] == 1


def test_signature_verification():
    body = b'{"a":1}'
    sig = "sha256=" + hmac.new(b"appsecret", body, hashlib.sha256).hexdigest()
    assert verify_signature(body, sig, "appsecret")
    assert not verify_signature(body, sig, "other")
    assert not verify_signature(body, None, "appsecret")
    assert not verify_signature(body, sig, "")


# --- HTTP routes ------------------------------------------------------------

@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", SecretStr("appsecret"))
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_VERIFY_TOKEN", SecretStr("verify-me"))
    from backend.app.main import app
    with TestClient(app) as c:
        yield c


def test_webhook_handshake(client):
    ok = client.get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me",
                                                  "hub.challenge": "42"})
    assert ok.status_code == 200 and ok.text == "42"
    bad = client.get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "nope",
                                                   "hub.challenge": "42"})
    assert bad.status_code == 403


def test_webhook_post_requires_valid_signature(client):
    body = json.dumps(_status_payload("wamid.none", "delivered")).encode()
    assert client.post("/webhooks/whatsapp", content=body).status_code == 401
    assert client.post("/webhooks/whatsapp", content=body,
                       headers={"X-Hub-Signature-256": "sha256=deadbeef"}).status_code == 401
    sig = "sha256=" + hmac.new(b"appsecret", body, hashlib.sha256).hexdigest()
    r = client.post("/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": sig,
                                                                 "Content-Type": "application/json"})
    assert r.status_code == 200 and r.json()["ignored"] == 1


def test_test_send_requires_admin_token(client):
    assert client.post("/api/notifications/whatsapp/test").status_code == 401
