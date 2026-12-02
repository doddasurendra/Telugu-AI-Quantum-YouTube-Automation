"""Per-project D5 state machine: persistence, guards and approval binding."""

import hashlib
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.pipeline import (S, TRANSITIONS, GateError, ProjectStateService, TransitionError,
                                       final_review_version)
from backend.app.db.models import (
    Approval, AuditLog, Claim, Notification, PublishRecord, QCReport, ScriptVersion, StateTransition, VideoRender,
)
from backend.app.db.session import current_revision, head_revision, make_engine, upgrade_to_head


@pytest.fixture()
def db(tmp_path):
    url = f"sqlite:///{(tmp_path / 'p.db').as_posix()}"
    upgrade_to_head(url)                       # real Alembic migrations, not create_all
    eng = make_engine(url)
    assert current_revision(eng) == head_revision()
    s = sessionmaker(bind=eng, expire_on_commit=False)()
    yield s
    s.close()


def uid(p):
    return f"{p}-{uuid.uuid4().hex[:8]}"


def walk(svc, pid, *states):
    for st in states:
        svc.transition(pid, st, actor="test")


def add_claim(db, pid, status="VERIFIED", notes=None):
    db.add(Claim(id=uid("CLM"), project_id=pid, claim_text="c", status=status, reviewer_notes=notes))
    db.flush()


def to_fact_check(svc, pid):
    walk(svc, pid, S.THREE_TOPICS_READY, S.WAITING_FOR_TOPIC_SELECTION, S.TOPIC_SELECTED,
         S.RESEARCH_IN_PROGRESS, S.FACT_CHECK_IN_PROGRESS)


def to_script_review(svc, pid):
    to_fact_check(svc, pid)
    add_claim(svc.db, pid)
    walk(svc, pid, S.SCRIPT_DRAFT_READY, S.WAITING_FOR_SCRIPT_APPROVAL)


def add_script(db, pid, n=1, text="తెలుగు స్క్రిప్ట్"):
    sha = hashlib.sha256(text.encode()).hexdigest()
    sv = ScriptVersion(id=uid("SCR"), project_id=pid, version_number=n, script_text=text, content_sha256=sha)
    db.add(sv); db.flush()
    return sv


def approve(db, pid, stage, version, decision="APPROVE", via="DASHBOARD"):
    db.add(Approval(id=uid("APR"), project_id=pid, stage=stage, object_type="x", object_id="x",
                    object_version=version, decision=decision, reviewer="owner", via_channel=via))
    db.flush()


def add_render(db, pid, sv, is_mock=False, sha="f" * 64, qc="PASS", qc_sha=None):
    r = VideoRender(id=uid("RND"), project_id=pid, script_version_id=sv.id, output_path="x.mp4",
                    file_sha256=sha, is_mock=is_mock, qc_status=qc, metadata_version="meta-1",
                    thumbnail_sha256="t" * 64)
    db.add(r); db.flush()
    db.add(QCReport(id=uid("QC"), render_id=r.id, render_sha256=qc_sha or sha, overall_status=qc, checks=[]))
    db.flush()
    return r


def to_qc(svc, db, pid):
    sv = add_script(db, pid)
    to_script_review(svc, pid)
    approve(db, pid, "SCRIPT", sv.content_sha256)
    walk(svc, pid, S.SCRIPT_APPROVED, S.VIDEO_PRODUCTION_IN_PROGRESS, S.VIDEO_QC_IN_PROGRESS)
    return sv


def notify(db, pid, r, channels=("EMAIL", "WHATSAPP"), status="DELIVERED"):
    for ch in channels:
        db.add(Notification(id=uid("NTF"), project_id=pid, channel=ch, kind="FINAL_REVIEW",
                            object_version=final_review_version(r), status=status))
    db.flush()


def _to_waiting(svc, db, pid, sha="c" * 64):
    sv = to_qc(svc, db, pid)
    r = add_render(db, pid, sv, sha=sha)
    svc.transition(pid, S.VIDEO_READY_FOR_HUMAN_REVIEW, actor="qc")
    notify(db, pid, r)
    svc.transition(pid, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL, actor="notifier")
    return r


def reverify(db, pid, handle="@SurendraTechVerse"):
    db.add(AuditLog(actor="publisher", action="CHANNEL_REVERIFIED", object_id=pid,
                    details={"handle": handle, "channel_id": "UCx"}))
    db.flush()


# ---------------------------------------------------------------------------

def test_create_is_persisted_and_audited(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T1")
    assert p.state == S.DAILY_RESEARCH_STARTED.value and p.production_mode == "FACELESS"
    assert db.scalars(select(StateTransition).where(StateTransition.project_id == p.id)).first()
    assert db.scalars(select(AuditLog).where(AuditLog.object_id == p.id)).first()


def test_idempotent_create(db):
    svc = ProjectStateService(db)
    a = svc.create_project("ASTRA-T2", idempotency_key="run-2026-12-02")
    b = svc.create_project("ASTRA-T2b", idempotency_key="run-2026-12-02")
    assert a.id == b.id


def test_illegal_transition_rejected(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T3")
    with pytest.raises(TransitionError):
        svc.transition(p.id, S.YOUTUBE_UPLOAD_IN_PROGRESS, actor="x")


def test_failed_reachable_everywhere_and_needs_reason(db):
    assert all(S.FAILED in TRANSITIONS[s] for s in S if s not in (S.FAILED, S.COMPLETED))
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T4")
    with pytest.raises(TransitionError, match="reason"):
        svc.transition(p.id, S.FAILED, actor="x")
    svc.transition(p.id, S.FAILED, actor="x", reason="search API timeout")
    svc.transition(p.id, S.DAILY_RESEARCH_STARTED, actor="owner", reason="manual retry")
    assert p.retry_count == 1


@pytest.mark.parametrize("target", [S.ARCHIVING_IN_PROGRESS, S.READY_FOR_YOUTUBE_UPLOAD,
                                    S.VIDEO_PRODUCTION_IN_PROGRESS])
def test_failed_restart_cannot_skip_gates(db, target):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T4b")
    svc.transition(p.id, S.FAILED, actor="x", reason="boom")
    with pytest.raises(GateError):
        svc.transition(p.id, target, actor="x")


def test_fact_check_must_pass_before_script(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-FC")
    to_fact_check(svc, p.id)
    with pytest.raises(GateError, match="No claim ledger"):
        svc.transition(p.id, S.SCRIPT_DRAFT_READY, actor="x")
    add_claim(db, p.id, "VERIFIED")
    add_claim(db, p.id, "UNVERIFIED")                       # inserted unsupported claim (D7)
    with pytest.raises(GateError, match="unverified"):
        svc.transition(p.id, S.SCRIPT_DRAFT_READY, actor="x")
    svc.transition(p.id, S.FACT_CHECK_FAILED_OR_REVISION_REQUIRED, actor="fact-checker")
    db.query(Claim).filter(Claim.status == "UNVERIFIED").delete()
    add_claim(db, p.id, "PARTIALLY_SUPPORTED")              # needs a caveat
    svc.transition(p.id, S.FACT_CHECK_IN_PROGRESS, actor="x")
    with pytest.raises(GateError):
        svc.transition(p.id, S.SCRIPT_DRAFT_READY, actor="x")
    db.query(Claim).filter(Claim.status == "PARTIALLY_SUPPORTED").update({"reviewer_notes": "prototype only"})
    svc.transition(p.id, S.SCRIPT_DRAFT_READY, actor="x")


def test_script_approval_required_and_bound_to_hash(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T5")
    sv1 = add_script(db, p.id, 1, "v1")
    to_script_review(svc, p.id)
    with pytest.raises(GateError, match="no valid human APPROVE"):
        svc.transition(p.id, S.SCRIPT_APPROVED, actor="x")
    approve(db, p.id, "SCRIPT", sv1.content_sha256)
    add_script(db, p.id, 2, "v2 edited")            # material edit after approval
    with pytest.raises(GateError):
        svc.transition(p.id, S.SCRIPT_APPROVED, actor="x")


def test_faceless_default_skips_avatar_and_avatar_requires_mode(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T6")
    sv = add_script(db, p.id)
    to_script_review(svc, p.id)
    approve(db, p.id, "SCRIPT", sv.content_sha256)
    svc.transition(p.id, S.SCRIPT_APPROVED, actor="x")
    with pytest.raises(GateError, match="AVATAR"):
        svc.transition(p.id, S.AVATAR_RENDERING, actor="x")
    svc.transition(p.id, S.VIDEO_PRODUCTION_IN_PROGRESS, actor="x")


def test_avatar_mode_requires_human_pass(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T7", production_mode="AVATAR")
    sv = add_script(db, p.id)
    to_script_review(svc, p.id)
    approve(db, p.id, "SCRIPT", sv.content_sha256)
    svc.transition(p.id, S.SCRIPT_APPROVED, actor="x")
    with pytest.raises(GateError):
        svc.transition(p.id, S.VIDEO_PRODUCTION_IN_PROGRESS, actor="x")
    walk(svc, p.id, S.AVATAR_RENDERING, S.AVATAR_REVIEW)
    with pytest.raises(GateError, match="calibration"):
        svc.transition(p.id, S.VIDEO_PRODUCTION_IN_PROGRESS, actor="x")
    approve(db, p.id, "AVATAR_SAMPLE", sv.content_sha256)
    svc.transition(p.id, S.VIDEO_PRODUCTION_IN_PROGRESS, actor="x")


def test_simulated_render_never_passes_qc_gate(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T8")
    sv = to_qc(svc, db, p.id)
    add_render(db, p.id, sv, is_mock=True)
    with pytest.raises(GateError, match="SIMULATED"):
        svc.transition(p.id, S.VIDEO_READY_FOR_HUMAN_REVIEW, actor="x")
    svc.transition(p.id, S.VIDEO_QC_BLOCKED_OR_REVISION_REQUIRED, actor="qc")


def test_blocked_qc_or_qc_for_other_file_rejected(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T9")
    sv = to_qc(svc, db, p.id)
    add_render(db, p.id, sv, qc="BLOCKED")
    with pytest.raises(GateError, match="QC"):
        svc.transition(p.id, S.VIDEO_READY_FOR_HUMAN_REVIEW, actor="x")
    db.query(QCReport).delete(); db.query(VideoRender).delete()
    add_render(db, p.id, sv, sha="a" * 64, qc_sha="b" * 64)
    with pytest.raises(GateError, match="different file hash"):
        svc.transition(p.id, S.VIDEO_READY_FOR_HUMAN_REVIEW, actor="x")


def test_email_only_review_needs_just_email(db, monkeypatch):
    from backend.app.core.config import settings
    monkeypatch.setattr(settings, "REVIEW_NOTIFICATION_CHANNELS", ["EMAIL"])
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-EO")
    sv = to_qc(svc, db, p.id)
    r = add_render(db, p.id, sv)
    svc.transition(p.id, S.VIDEO_READY_FOR_HUMAN_REVIEW, actor="qc")
    notify(db, p.id, r, channels=("EMAIL",), status="FAILED")
    with pytest.raises(GateError, match="EMAIL"):
        svc.transition(p.id, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL, actor="x")
    notify(db, p.id, r, channels=("EMAIL",))
    svc.transition(p.id, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL, actor="x")


def test_review_must_be_delivered_on_all_channels(db, monkeypatch):
    from backend.app.core.config import settings
    monkeypatch.setattr(settings, "REVIEW_NOTIFICATION_CHANNELS", ["EMAIL", "WHATSAPP"])
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-NT")
    sv = to_qc(svc, db, p.id)
    r = add_render(db, p.id, sv)
    svc.transition(p.id, S.VIDEO_READY_FOR_HUMAN_REVIEW, actor="qc")
    with pytest.raises(GateError, match="not delivered"):
        svc.transition(p.id, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL, actor="x")
    notify(db, p.id, r, channels=("EMAIL",))
    notify(db, p.id, r, channels=("WHATSAPP",), status="FAILED")      # failed delivery != delivered
    with pytest.raises(GateError, match="WHATSAPP"):
        svc.transition(p.id, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL, actor="x")
    notify(db, p.id, r, channels=("WHATSAPP",))
    svc.transition(p.id, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL, actor="x")


def test_no_response_stays_waiting_and_wrong_version_approval_rejected(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T10")
    r = _to_waiting(svc, db, p.id)
    with pytest.raises(GateError):                        # silence != approval
        svc.transition(p.id, S.HUMAN_APPROVED, actor="x")
    approve(db, p.id, "FINAL_VIDEO", r.file_sha256)       # hash only, missing metadata+thumbnail
    with pytest.raises(GateError, match="metadata"):
        svc.transition(p.id, S.HUMAN_APPROVED, actor="x")
    assert p.state == S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL.value


def test_changed_thumbnail_invalidates_bound_approval(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-TH")
    r = _to_waiting(svc, db, p.id)
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r))
    r.thumbnail_sha256 = "n" * 64                         # thumbnail replaced after approval
    db.flush()
    with pytest.raises(GateError):
        svc.transition(p.id, S.HUMAN_APPROVED, actor="x")


def test_conflicting_decisions_pause(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-CF")
    r = _to_waiting(svc, db, p.id)
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r), "APPROVE", via="EMAIL")
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r), "REJECT", via="WHATSAPP")
    with pytest.raises(GateError, match="Conflicting"):
        svc.transition(p.id, S.HUMAN_APPROVED, actor="x")


def test_reject_after_approve_blocks_and_invalidation_blocks_upload(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T11")
    r = _to_waiting(svc, db, p.id)
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r))
    svc.transition(p.id, S.HUMAN_APPROVED, actor="owner")
    svc.invalidate_approvals(p.id, "FINAL_VIDEO", actor="system", reason="thumbnail changed")
    with pytest.raises(GateError):
        svc.transition(p.id, S.READY_FOR_YOUTUBE_UPLOAD, actor="x")


def test_mock_project_can_never_be_approved(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T12", is_mock=True)
    r = _to_waiting(svc, db, p.id)
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r))
    with pytest.raises(GateError, match="Mock"):
        svc.transition(p.id, S.HUMAN_APPROVED, actor="x")


def test_upload_requires_channel_reverification(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-CH")
    r = _to_waiting(svc, db, p.id)
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r))
    walk(svc, p.id, S.HUMAN_APPROVED, S.READY_FOR_YOUTUBE_UPLOAD)
    with pytest.raises(GateError, match="re-verified"):
        svc.transition(p.id, S.YOUTUBE_UPLOAD_IN_PROGRESS, actor="publisher")
    reverify(db, p.id, handle="@SomeOtherChannel")
    with pytest.raises(GateError, match="does not match"):
        svc.transition(p.id, S.YOUTUBE_UPLOAD_IN_PROGRESS, actor="publisher")
    reverify(db, p.id)
    svc.transition(p.id, S.YOUTUBE_UPLOAD_IN_PROGRESS, actor="publisher")


def test_published_requires_real_remote_video_id(db):
    svc = ProjectStateService(db)
    p = svc.create_project("ASTRA-T13")
    r = _to_waiting(svc, db, p.id)
    approve(db, p.id, "FINAL_VIDEO", final_review_version(r))
    walk(svc, p.id, S.HUMAN_APPROVED, S.READY_FOR_YOUTUBE_UPLOAD)
    reverify(db, p.id)
    svc.transition(p.id, S.YOUTUBE_UPLOAD_IN_PROGRESS, actor="publisher")
    db.add(PublishRecord(id=uid("PUB"), render_id=r.id, idempotency_key=uid("k"), metadata_version="m1",
                         status="FAILED"))
    db.flush()
    with pytest.raises(GateError, match="real YouTube video id"):
        svc.transition(p.id, S.YOUTUBE_PUBLISHED_OR_SCHEDULED, actor="publisher")
    svc.transition(p.id, S.FAILED, actor="publisher", reason="upload 403 quotaExceeded")
    assert p.state == "FAILED"
