"""Authoritative per-project pipeline state machine (Part D5, merged with B11).

Unlike the legacy `state_machine.py` (one global in-memory instance), every
project's state is persisted in `projects.state`, every transition is written
to `state_transitions` + `audit_log`, and gate transitions are guarded by
database checks so a downstream stage can never run on an unapproved,
outdated, simulated or failed artifact.

B11 name mapping (B11 -> D5):
  PENDING_RESEARCH -> DAILY_RESEARCH_STARTED      TOPICS_READY -> THREE_TOPICS_READY
  SCRIPT_DRAFT -> SCRIPT_DRAFT_READY              SCRIPT_REVIEW -> WAITING_FOR_SCRIPT_APPROVAL
  VIDEO_RENDERING -> VIDEO_PRODUCTION_IN_PROGRESS QC_BLOCKED -> VIDEO_QC_BLOCKED_OR_REVISION_REQUIRED
  QC_PASSED/FINAL_REVIEW -> VIDEO_READY_FOR_HUMAN_REVIEW / WAITING_FOR_EMAIL_WHATSAPP_APPROVAL
  APPROVED_TO_PUBLISH -> HUMAN_APPROVED / READY_FOR_YOUTUBE_UPLOAD
  UPLOADING -> YOUTUBE_UPLOAD_IN_PROGRESS         PUBLISHED -> YOUTUBE_PUBLISHED_OR_SCHEDULED
  ARCHIVED -> ARCHIVING_IN_PROGRESS / COMPLETED   AVATAR_RENDERING, AVATAR_REVIEW: avatar mode only
"""

from __future__ import annotations

import uuid
from enum import Enum
from typing import Callable, Dict, Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.models import (
    Approval, AuditLog, Claim, Notification, Project, PublishRecord, QCReport, ScriptVersion,
    StateTransition, VideoRender,
)

# Claim statuses that may appear in a script. PARTIALLY_SUPPORTED additionally
# needs reviewer notes (the caveat). Everything else blocks the script.
ALLOWED_CLAIM_STATUSES = {"VERIFIED", "OPINION_ANALYSIS", "PARTIALLY_SUPPORTED"}


class S(str, Enum):
    DAILY_RESEARCH_STARTED = "DAILY_RESEARCH_STARTED"
    THREE_TOPICS_READY = "THREE_TOPICS_READY"
    WAITING_FOR_TOPIC_SELECTION = "WAITING_FOR_TOPIC_SELECTION"
    TOPIC_SELECTED = "TOPIC_SELECTED"
    RESEARCH_IN_PROGRESS = "RESEARCH_IN_PROGRESS"
    FACT_CHECK_IN_PROGRESS = "FACT_CHECK_IN_PROGRESS"
    FACT_CHECK_FAILED_OR_REVISION_REQUIRED = "FACT_CHECK_FAILED_OR_REVISION_REQUIRED"
    SCRIPT_DRAFT_READY = "SCRIPT_DRAFT_READY"
    WAITING_FOR_SCRIPT_APPROVAL = "WAITING_FOR_SCRIPT_APPROVAL"
    SCRIPT_APPROVED = "SCRIPT_APPROVED"
    AVATAR_RENDERING = "AVATAR_RENDERING"
    AVATAR_REVIEW = "AVATAR_REVIEW"
    VIDEO_PRODUCTION_IN_PROGRESS = "VIDEO_PRODUCTION_IN_PROGRESS"
    VIDEO_QC_IN_PROGRESS = "VIDEO_QC_IN_PROGRESS"
    VIDEO_QC_BLOCKED_OR_REVISION_REQUIRED = "VIDEO_QC_BLOCKED_OR_REVISION_REQUIRED"
    VIDEO_READY_FOR_HUMAN_REVIEW = "VIDEO_READY_FOR_HUMAN_REVIEW"
    WAITING_FOR_EMAIL_WHATSAPP_APPROVAL = "WAITING_FOR_EMAIL_WHATSAPP_APPROVAL"
    HUMAN_CHANGES_REQUESTED = "HUMAN_CHANGES_REQUESTED"
    HUMAN_REJECTED = "HUMAN_REJECTED"
    HUMAN_APPROVED = "HUMAN_APPROVED"
    READY_FOR_YOUTUBE_UPLOAD = "READY_FOR_YOUTUBE_UPLOAD"
    YOUTUBE_UPLOAD_IN_PROGRESS = "YOUTUBE_UPLOAD_IN_PROGRESS"
    YOUTUBE_PUBLISHED_OR_SCHEDULED = "YOUTUBE_PUBLISHED_OR_SCHEDULED"
    ARCHIVING_IN_PROGRESS = "ARCHIVING_IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


TERMINAL: Set[S] = {S.COMPLETED}

TRANSITIONS: Dict[S, Set[S]] = {
    S.DAILY_RESEARCH_STARTED: {S.THREE_TOPICS_READY},
    S.THREE_TOPICS_READY: {S.WAITING_FOR_TOPIC_SELECTION},
    S.WAITING_FOR_TOPIC_SELECTION: {S.TOPIC_SELECTED, S.DAILY_RESEARCH_STARTED},
    S.TOPIC_SELECTED: {S.RESEARCH_IN_PROGRESS},
    S.RESEARCH_IN_PROGRESS: {S.FACT_CHECK_IN_PROGRESS},
    S.FACT_CHECK_IN_PROGRESS: {S.SCRIPT_DRAFT_READY, S.FACT_CHECK_FAILED_OR_REVISION_REQUIRED},
    S.FACT_CHECK_FAILED_OR_REVISION_REQUIRED: {S.RESEARCH_IN_PROGRESS, S.FACT_CHECK_IN_PROGRESS},
    S.SCRIPT_DRAFT_READY: {S.WAITING_FOR_SCRIPT_APPROVAL},
    S.WAITING_FOR_SCRIPT_APPROVAL: {S.SCRIPT_APPROVED, S.FACT_CHECK_IN_PROGRESS, S.RESEARCH_IN_PROGRESS},
    S.SCRIPT_APPROVED: {S.VIDEO_PRODUCTION_IN_PROGRESS, S.AVATAR_RENDERING},
    S.AVATAR_RENDERING: {S.AVATAR_REVIEW},
    S.AVATAR_REVIEW: {S.VIDEO_PRODUCTION_IN_PROGRESS, S.AVATAR_RENDERING},
    S.VIDEO_PRODUCTION_IN_PROGRESS: {S.VIDEO_QC_IN_PROGRESS},
    S.VIDEO_QC_IN_PROGRESS: {S.VIDEO_READY_FOR_HUMAN_REVIEW, S.VIDEO_QC_BLOCKED_OR_REVISION_REQUIRED},
    S.VIDEO_QC_BLOCKED_OR_REVISION_REQUIRED: {S.VIDEO_PRODUCTION_IN_PROGRESS, S.FACT_CHECK_IN_PROGRESS},
    S.VIDEO_READY_FOR_HUMAN_REVIEW: {S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL},
    S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL: {S.HUMAN_APPROVED, S.HUMAN_CHANGES_REQUESTED, S.HUMAN_REJECTED},
    S.HUMAN_CHANGES_REQUESTED: {S.VIDEO_PRODUCTION_IN_PROGRESS, S.FACT_CHECK_IN_PROGRESS},
    S.HUMAN_REJECTED: {S.VIDEO_PRODUCTION_IN_PROGRESS, S.RESEARCH_IN_PROGRESS},
    S.HUMAN_APPROVED: {S.READY_FOR_YOUTUBE_UPLOAD, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL},
    S.READY_FOR_YOUTUBE_UPLOAD: {S.YOUTUBE_UPLOAD_IN_PROGRESS, S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL},
    S.YOUTUBE_UPLOAD_IN_PROGRESS: {S.YOUTUBE_PUBLISHED_OR_SCHEDULED},
    S.YOUTUBE_PUBLISHED_OR_SCHEDULED: {S.ARCHIVING_IN_PROGRESS},
    S.ARCHIVING_IN_PROGRESS: {S.COMPLETED},
    S.COMPLETED: set(),
    # Manual recovery: restart from a stage entry point. Guards still apply.
    S.FAILED: {S.DAILY_RESEARCH_STARTED, S.RESEARCH_IN_PROGRESS, S.FACT_CHECK_IN_PROGRESS,
               S.VIDEO_PRODUCTION_IN_PROGRESS, S.READY_FOR_YOUTUBE_UPLOAD, S.ARCHIVING_IN_PROGRESS},
}
# FAILED is reachable from every non-terminal state (D5).
for _s in S:
    if _s not in TERMINAL and _s is not S.FAILED:
        TRANSITIONS[_s].add(S.FAILED)


class TransitionError(Exception):
    """Illegal edge in the state graph."""


class GateError(Exception):
    """Legal edge, but a gate precondition (approval/QC/version) is not met."""


# --------------------------------------------------------------------------
# Gate guards. Each returns None if OK, else raises GateError.
# --------------------------------------------------------------------------

def _latest_script(db: Session, project_id: str) -> Optional[ScriptVersion]:
    return db.scalars(select(ScriptVersion).where(ScriptVersion.project_id == project_id)
                      .order_by(ScriptVersion.version_number.desc())).first()


def _latest_render(db: Session, project_id: str) -> Optional[VideoRender]:
    return db.scalars(select(VideoRender).where(VideoRender.project_id == project_id)
                      .order_by(VideoRender.render_version.desc())).first()


def _valid_approval(db: Session, project_id: str, stage: str, version: str) -> Optional[Approval]:
    rows = db.scalars(select(Approval).where(Approval.project_id == project_id, Approval.stage == stage,
                                             Approval.invalidated.is_(False))
                      .order_by(Approval.created_at.desc())).all()
    same_version = {a.decision for a in rows if a.object_version == version}
    if "APPROVE" in same_version and len(same_version) > 1:
        # D4: conflicting decisions (e.g. APPROVE by email, REJECT by WhatsApp) pause for the owner.
        raise GateError("Conflicting reviewer decisions for this version; the owner must resolve them")
    latest = rows[0] if rows else None
    if latest and latest.decision == "APPROVE" and latest.object_version == version:
        return latest
    return None


def final_review_version(r: VideoRender) -> str:
    """The exact thing a reviewer approves: video bytes + metadata + thumbnail."""
    if not (r.file_sha256 and r.metadata_version and r.thumbnail_sha256):
        raise GateError("Render lacks file hash, metadata version or thumbnail hash; cannot be reviewed")
    return f"{r.file_sha256}:{r.metadata_version}:{r.thumbnail_sha256}"


def _guard_fact_checked(db: Session, p: Project) -> None:
    claims = db.scalars(select(Claim).where(Claim.project_id == p.id)).all()
    if not claims:
        raise GateError("No claim ledger for this project; fact-check has not run")
    bad = [c.id for c in claims if c.status not in ALLOWED_CLAIM_STATUSES
           or (c.status == "PARTIALLY_SUPPORTED" and not (c.reviewer_notes or "").strip())]
    if bad:
        raise GateError(f"{len(bad)} claim(s) unverified/disputed/rejected or partially supported without caveat")


def _guard_review_delivered(db: Session, p: Project) -> None:
    r = _render_for_review(db, p)
    version = final_review_version(r)
    delivered = {n.channel for n in db.scalars(select(Notification).where(
        Notification.project_id == p.id, Notification.kind == "FINAL_REVIEW",
        Notification.object_version == version, Notification.status.in_(("SENT", "DELIVERED")))).all()}
    missing = [c for c in settings.REVIEW_NOTIFICATION_CHANNELS if c not in delivered]
    if missing:
        raise GateError(f"Review package not delivered via {missing} for the current version")


def _guard_channel_reverified(db: Session, p: Project) -> None:
    _guard_final_approval(db, p)
    approved_at = db.scalars(select(StateTransition.created_at).where(
        StateTransition.project_id == p.id, StateTransition.to_state == S.HUMAN_APPROVED.value)
        .order_by(StateTransition.created_at.desc())).first()
    check = db.scalars(select(AuditLog).where(AuditLog.object_id == p.id, AuditLog.action == "CHANNEL_REVERIFIED")
                       .order_by(AuditLog.ts.desc())).first()
    if check is None or (approved_at and check.ts < approved_at):
        raise GateError("Target channel has not been re-verified since approval")
    if (check.details or {}).get("handle", "").lower() != settings.EXPECTED_CHANNEL_HANDLE.lower():
        raise GateError("Re-verified channel does not match EXPECTED_CHANNEL_HANDLE")


def _guard_script_approved(db: Session, p: Project) -> None:
    sv = _latest_script(db, p.id)
    if sv is None:
        raise GateError("No script version exists")
    if not _valid_approval(db, p.id, "SCRIPT", sv.content_sha256):
        raise GateError(f"Latest script v{sv.version_number} has no valid human APPROVE for hash {sv.content_sha256[:12]}")


def _guard_mode_faceless_or_avatar_passed(db: Session, p: Project) -> None:
    _guard_script_approved(db, p)
    if p.state == S.SCRIPT_APPROVED.value and p.production_mode == "AVATAR":
        raise GateError("Avatar mode must pass AVATAR_RENDERING -> AVATAR_REVIEW (PASS) first")
    if p.state == S.AVATAR_REVIEW.value:
        sv = _latest_script(db, p.id)
        if not _valid_approval(db, p.id, "AVATAR_SAMPLE", sv.content_sha256):
            raise GateError("Avatar calibration sample has no human PASS")


def _guard_avatar_mode(db: Session, p: Project) -> None:
    if p.production_mode != "AVATAR":
        raise GateError("Avatar rendering only runs when production_mode=AVATAR (faceless is default)")
    _guard_script_approved(db, p)


def _render_for_review(db: Session, p: Project) -> VideoRender:
    r = _latest_render(db, p.id)
    if r is None:
        raise GateError("No render exists")
    if r.is_mock:
        raise GateError("Render is SIMULATED/mock; simulated output can never pass QC or be approved")
    if not r.file_sha256:
        raise GateError("Render has no file hash (file bytes were never hashed)")
    return r


def _guard_qc_passed(db: Session, p: Project) -> None:
    r = _render_for_review(db, p)
    qc = db.scalars(select(QCReport).where(QCReport.render_id == r.id).order_by(QCReport.created_at.desc())).first()
    if qc is None or qc.overall_status not in ("PASS", "WARNING"):
        raise GateError("No PASS/WARNING QC report for the latest render")
    if qc.render_sha256 != r.file_sha256:
        raise GateError("QC report was produced for a different file hash")


def _guard_final_approval(db: Session, p: Project) -> None:
    if p.is_mock:
        raise GateError("Mock/sample projects can never be approved for upload")
    _guard_qc_passed(db, p)
    r = _latest_render(db, p.id)
    if not _valid_approval(db, p.id, "FINAL_VIDEO", final_review_version(r)):
        raise GateError("No valid human APPROVE bound to the latest render hash + metadata + thumbnail")


def _guard_published(db: Session, p: Project) -> None:
    r = _latest_render(db, p.id)
    rec = db.scalars(select(PublishRecord).where(PublishRecord.render_id == r.id,
                                                 PublishRecord.status.in_(("UPLOADED", "SCHEDULED")))).first() if r else None
    if rec is None or not rec.remote_video_id:
        raise GateError("No successful publish record with a real YouTube video id")


GUARDS: Dict[S, Callable[[Session, Project], None]] = {
    S.SCRIPT_DRAFT_READY: _guard_fact_checked,
    S.SCRIPT_APPROVED: _guard_script_approved,
    S.AVATAR_RENDERING: _guard_avatar_mode,
    S.VIDEO_PRODUCTION_IN_PROGRESS: _guard_mode_faceless_or_avatar_passed,
    S.VIDEO_READY_FOR_HUMAN_REVIEW: _guard_qc_passed,
    S.WAITING_FOR_EMAIL_WHATSAPP_APPROVAL: _guard_review_delivered,
    S.HUMAN_APPROVED: _guard_final_approval,
    S.READY_FOR_YOUTUBE_UPLOAD: _guard_final_approval,
    S.YOUTUBE_UPLOAD_IN_PROGRESS: _guard_channel_reverified,
    S.YOUTUBE_PUBLISHED_OR_SCHEDULED: _guard_published,
    # Also guarded so FAILED -> ARCHIVING cannot skip approval/publishing.
    S.ARCHIVING_IN_PROGRESS: _guard_published,
    S.COMPLETED: _guard_published,
}


class ProjectStateService:
    """Creates projects and performs guarded, audited transitions."""

    def __init__(self, db: Session):
        self.db = db

    def create_project(self, project_code: str, production_mode: str = "FACELESS",
                       is_mock: bool = False, idempotency_key: Optional[str] = None,
                       actor: str = "ORCHESTRATOR") -> Project:
        if idempotency_key:
            existing = self.db.scalars(select(Project).where(Project.idempotency_key == idempotency_key)).first()
            if existing:
                return existing
        p = Project(id=f"PRJ-{uuid.uuid4().hex[:12]}", project_code=project_code,
                    production_mode=production_mode, state=S.DAILY_RESEARCH_STARTED.value,
                    is_mock=is_mock, idempotency_key=idempotency_key)
        self.db.add(p)
        self.db.flush()
        self._record(p, None, S.DAILY_RESEARCH_STARTED, actor, "project created", None, None)
        return p

    def transition(self, project_id: str, target: S, actor: str, reason: str = "",
                   input_version: Optional[str] = None, output_artifact: Optional[str] = None) -> Project:
        p = self.db.get(Project, project_id)
        if p is None:
            raise TransitionError(f"Unknown project {project_id}")
        current = S(p.state)
        if target not in TRANSITIONS[current]:
            raise TransitionError(f"Illegal transition {current.value} -> {target.value}")
        if target is S.FAILED and not reason:
            raise TransitionError("FAILED requires a reason")
        guard = GUARDS.get(target)
        if guard:
            guard(self.db, p)
        if current is S.FAILED:
            p.retry_count += 1
        p.failure_reason = reason if target is S.FAILED else None
        p.state = target.value
        self._record(p, current, target, actor, reason, input_version, output_artifact)
        return p

    def invalidate_approvals(self, project_id: str, stage: str, actor: str, reason: str) -> int:
        """Any material change to script/video/metadata invalidates prior approvals."""
        rows = self.db.scalars(select(Approval).where(Approval.project_id == project_id, Approval.stage == stage,
                                                      Approval.invalidated.is_(False))).all()
        for a in rows:
            a.invalidated = True
        self.db.add(AuditLog(actor=actor, action="APPROVALS_INVALIDATED", object_type="project",
                             object_id=project_id, details={"stage": stage, "count": len(rows), "reason": reason}))
        return len(rows)

    def _record(self, p: Project, frm: Optional[S], to: S, actor: str, reason: str,
                input_version: Optional[str], output_artifact: Optional[str]) -> None:
        self.db.add(StateTransition(project_id=p.id, from_state=frm.value if frm else None, to_state=to.value,
                                    actor=actor, reason=reason or None, input_version=input_version,
                                    output_artifact=output_artifact))
        self.db.add(AuditLog(actor=actor, action="STATE_TRANSITION", object_type="project", object_id=p.id,
                             details={"from": frm.value if frm else None, "to": to.value, "reason": reason,
                                      "input_version": input_version, "output_artifact": output_artifact}))
        self.db.flush()
