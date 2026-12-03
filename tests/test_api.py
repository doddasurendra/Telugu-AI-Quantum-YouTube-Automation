"""HTTP layer: admin token, honest /health, signed email links."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import ActionToken, AuditLog, Decision, Project
from app.main import create_app
from app.pipeline import versions as V
from app.pipeline.state_machine import StateMachine
from app.pipeline.states import State
from app.security import issue_action_token
from tests.helpers import Flow, make_env

S = State


@pytest.fixture
def db(app):
    s = app.state.session_factory()
    yield s
    s.close()


@pytest.fixture
def api_flow(app, db, tmp_path):
    sm = StateMachine(db, app.state.env)
    p = sm.create_project("api:1", "API test", "test")
    return Flow(sm, p, tmp_path / "media")


def _link(db, app, flow, action, version):
    tok = issue_action_token(db, app.state.env, action=action, project_id=flow.p.id, version=version)
    db.commit()
    return f"/actions/{tok}"


# --- admin token -----------------------------------------------------------------------


def test_changes_need_admin_token(client, admin):
    assert client.put("/api/settings", json={"kill_switch": True}).status_code == 401
    assert client.put("/api/settings", json={"kill_switch": True}, headers={"X-Admin-Token": "wrong"}).status_code == 401
    assert client.post("/api/projects/sample", json={}).status_code == 401
    assert client.post("/api/kill-switch", json={"on": True}).status_code == 401
    assert client.put("/api/settings", json={"kill_switch": True}, headers=admin).status_code == 200


def test_changes_disabled_when_admin_token_not_configured(tmp_path):
    app = create_app(make_env(tmp_path, admin_token=""))
    with TestClient(app) as c:
        r = c.put("/api/settings", json={"kill_switch": True}, headers={"X-Admin-Token": ""})
        assert r.status_code == 503 and "ADMIN_TOKEN" in r.text


def test_foreign_host_header_rejected(client):
    assert client.get("/api/health", headers={"Host": "evil.example.com"}).status_code == 400


def test_settings_api_rejects_disabling_gate3_and_whatsapp(client, admin):
    r = client.put("/api/settings", json={"final_approval_required": False}, headers=admin)
    assert r.status_code == 422
    r = client.put("/api/settings", json={"notification_channel": "whatsapp"}, headers=admin)
    assert r.status_code == 422
    assert client.get("/api/settings").json()["notification_channel"] == "email"


def test_kill_switch_endpoint(client, admin):
    assert client.post("/api/kill-switch", json={"on": True}, headers=admin).json() == {"kill_switch": True}
    assert client.get("/api/health").json()["controls"]["kill_switch"].startswith("ON")


# --- /health honesty -------------------------------------------------------------------------


def test_health_is_honest_without_credentials(client):
    h = client.get("/api/health").json()
    assert h["services"]["database"]["status"] == "OK"
    for name in ["llm_claude", "search", "text_to_speech", "email_gmail_smtp", "youtube", "google_drive", "notion", "git_archive"]:
        assert h["services"][name]["status"] == "NOT_CONNECTED", name
        assert "setup" in h["services"][name]
    assert h["services"]["ffmpeg"]["status"] in {"OK", "MISSING", "ERROR"}
    assert h["controls"]["public_publishing"].startswith("OFF")


def test_present_credentials_are_not_reported_as_connected(tmp_path):
    app = create_app(make_env(tmp_path, anthropic_api_key="sk-ant-not-a-real-key-123456"))
    with TestClient(app) as c:
        h = c.get("/api/health").json()
        assert h["services"]["llm_claude"]["status"] == "CONFIGURED_NOT_VERIFIED"
        assert "sk-ant" not in c.get("/health").text


def test_health_html_page(client):
    r = client.get("/health")
    assert r.status_code == 200 and "NOT_CONNECTED" in r.text and "database" in r.text


# --- sample projects via API ----------------------------------------------------------------------


def test_sample_project_api_is_labelled_and_cannot_be_decided(client, admin):
    p = client.post("/api/projects/sample", json={"title": "Gate check"}, headers=admin).json()
    assert p["title"] == "[SAMPLE] Gate check" and p["is_sample"]
    r = client.post(f"/api/projects/{p['id']}/decisions", json={"gate": "TOPIC", "decision": "SELECTED", "version": "card:1"}, headers=admin)
    assert r.status_code == 409 and "SAMPLE" in r.text


def test_refused_move_is_audited(client, admin, db):
    p = client.post("/api/projects/sample", json={}, headers=admin).json()
    r = client.post(f"/api/projects/{p['id']}/transition", json={"to_state": "THREE_TOPICS_READY", "reason": "try"}, headers=admin)
    assert r.status_code == 409 and "exactly 3" in r.text
    assert db.execute(select(AuditLog).where(AuditLog.event == "transition.refused")).first() is not None
    check = client.get(f"/api/projects/{p['id']}/check/THREE_TOPICS_READY").json()
    assert check["ok"] is False


# --- signed email links ---------------------------------------------------------------------------


def test_opening_a_link_changes_nothing(client, app, db, api_flow):
    api_flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    db.commit()
    url = _link(db, app, api_flow, "approve_script", V.script_version_key(V.latest_script(db, api_flow.p.id)))
    for _ in range(3):  # email scanners, previews, the owner opening it
        r = client.get(url)
        assert r.status_code == 200 and "Nothing has been recorded yet" in r.text
    db.expire_all()
    assert db.execute(select(Decision).where(Decision.gate == "SCRIPT")).first() is None
    assert db.execute(select(ActionToken)).scalar_one().used_at is None
    assert db.get(Project, api_flow.p.id).state == "WAITING_FOR_SCRIPT_APPROVAL"


def test_link_confirm_records_moves_and_cannot_be_reused(client, app, db, api_flow):
    api_flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    db.commit()
    url = _link(db, app, api_flow, "approve_script", V.script_version_key(V.latest_script(db, api_flow.p.id)))
    r = client.post(url)
    assert r.status_code == 200 and "SCRIPT_APPROVED" in r.text
    db.expire_all()
    assert db.get(Project, api_flow.p.id).state == "SCRIPT_APPROVED"
    r2 = client.post(url)
    assert r2.status_code == 409 and "already been used" in r2.text


def test_link_for_old_script_version_refused(client, app, db, api_flow):
    api_flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    old = V.script_version_key(V.latest_script(db, api_flow.p.id))
    url = _link(db, app, api_flow, "approve_script", old)
    api_flow.add_script("edited after the email went out")
    db.commit()
    r = client.post(url)
    assert r.status_code == 409 and "older version" in r.text
    db.expire_all()
    assert db.get(Project, api_flow.p.id).state == "WAITING_FOR_SCRIPT_APPROVAL"


def test_final_approval_link_bound_to_bundle(client, app, db, api_flow):
    api_flow.run_to(S.WAITING_FOR_EMAIL_APPROVAL)
    url = _link(db, app, api_flow, "approve_final", api_flow.bundle_key())
    api_flow.add_file("thumbnail", b"new thumbnail after the email")
    db.commit()
    r = client.post(url)
    assert r.status_code == 409 and "older version" in r.text


def test_final_approval_link_happy_path(client, app, db, api_flow):
    api_flow.run_to(S.WAITING_FOR_EMAIL_APPROVAL)
    url = _link(db, app, api_flow, "approve_final", api_flow.bundle_key())
    r = client.post(url)
    assert r.status_code == 200 and "HUMAN_APPROVED" in r.text


def test_garbage_and_expired_links(client, app, db, api_flow):
    assert client.get("/actions/garbage").status_code == 400
    assert client.post("/actions/garbage").status_code == 409
    tok = issue_action_token(db, app.state.env, action="select_topic", project_id=api_flow.p.id, version="card:1", now=0)
    db.commit()
    r = client.post(f"/actions/{tok}")
    assert r.status_code == 409 and "expired" in r.text.lower()
