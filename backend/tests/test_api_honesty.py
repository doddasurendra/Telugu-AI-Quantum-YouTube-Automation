"""API-level checks: auth on mutations, disabled bypasses, honest status."""

import pytest
from fastapi.testclient import TestClient

from backend.app.core.security import issue_action_token
from backend.app.main import app

ADMIN = {"X-Studio-Token": "test-admin-token"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_mutation_without_token_rejected(client):
    assert client.post("/api/topics/scout").status_code == 401
    assert client.post("/api/topics/scout", headers={"X-Studio-Token": "wrong"}).status_code == 401


def test_cors_rejects_foreign_origin_preflight(client):
    r = client.options("/api/topics/scout", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "X-Studio-Token"})
    assert r.headers.get("access-control-allow-origin") != "https://evil.example"


def test_gate_bypass_endpoint_disabled(client):
    assert client.post("/api/system/run-today-pipeline", headers=ADMIN).status_code == 410


def test_one_click_approve_upload_disabled(client):
    tok = issue_action_token("approve_video", "ASTRA-1")
    assert client.get(f"/api/email-action/approve-video?project_code=ASTRA-1&token={tok}").status_code == 410


def test_health_is_honest(client):
    h = client.get("/health").json()
    assert h["database"]["status"] == "OK"
    integ = h["integrations"]
    assert integ["youtube"]["status"] == "NOT_CONNECTED"
    assert integ["youtube"]["channel_verified"] is False
    assert integ["llm"]["status"] == "NOT_IMPLEMENTED"
    assert integ["youtube"]["expected_channel_handle"] == "@SurendraTechVerse"
    assert "notification_email" not in h and "@gmail" not in str(h)


def test_sample_topics_labelled_and_select_link_single_use(client):
    topics = client.post("/api/topics/scout", headers=ADMIN).json()
    t0 = topics[0] if isinstance(topics, list) else topics["topics"][0]
    assert t0["is_mock"] is True and t0["title_english"].startswith("[SAMPLE]")
    assert all("example.invalid" in u for u in t0["source_urls"])
    tok = issue_action_token("select_topic", t0["id"])
    url = f"/api/email-action/select-topic?topic_id={t0['id']}&token={tok}"
    assert client.get(url).status_code == 200
    assert client.get(url).status_code == 409            # replay rejected
    assert client.get(url.replace(tok, tok[:-3] + "AAA")).status_code == 403
