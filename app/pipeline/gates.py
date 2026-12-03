"""Gate checks, keyed by the state a project wants to ENTER.

Every check reads the database (and re-hashes files from disk for media). Nothing
an agent *says* is trusted. A missing decision never passes. Because gates are
keyed by the target state, a restart from FAILED has to pass exactly the same
checks as the normal path.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    ArchiveRecord,
    Claim,
    ClaimSource,
    Decision,
    Notification,
    Project,
    QCReport,
    Source,
    Upload,
)
from app.pipeline import versions as V
from app.pipeline.states import State
from app.settings import EnvSettings, StudioSettings

S = State

USABLE_WITHOUT_NOTE = {"VERIFIED", "OPINION_ANALYSIS"}
VALID_VERDICTS = {"VERIFIED", "PARTIALLY_SUPPORTED", "OPINION_ANALYSIS", "UNVERIFIED", "FALSE"}


@dataclass
class GateResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    version: Optional[str] = None  # the exact version this gate was passed for

    @staticmethod
    def fail(*reasons: str) -> "GateResult":
        return GateResult(False, list(reasons))


@dataclass
class GateContext:
    session: Session
    project: Project
    studio: StudioSettings
    env: EnvSettings


def _active_decisions(ctx: GateContext, gate: str, bound_version: Optional[str] = None) -> list[Decision]:
    stmt = select(Decision).where(
        Decision.project_id == ctx.project.id, Decision.gate == gate, Decision.status == "ACTIVE"
    )
    if bound_version is not None:
        stmt = stmt.where(Decision.bound_version == bound_version)
    return list(ctx.session.execute(stmt).scalars())


def _has_decision(ctx: GateContext, gate: str, bound_version: str, decision: str) -> bool:
    return any(d.decision == decision for d in _active_decisions(ctx, gate, bound_version))


# --- individual checks -------------------------------------------------------


def three_cards(ctx: GateContext) -> GateResult:
    cards = V.project_cards(ctx.session, ctx.project.id)
    if len(cards) != 3:
        return GateResult.fail(f"exactly 3 topic cards are required, found {len(cards)}")
    reasons = []
    for c in cards:
        urls = json.loads(c.source_urls_json or "[]")
        good = [u for u in urls if urlparse(u).scheme in ("http", "https") and urlparse(u).netloc]
        if not good:
            reasons.append(f"topic card {c.id} has no real source URL")
        if c.story_type not in {"Breaking News", "Explainer", "Tool/Tutorial", "Future/Impact"}:
            reasons.append(f"topic card {c.id} has an unknown story type {c.story_type!r}")
    return GateResult(not reasons, reasons)


def topic_selected(ctx: GateContext) -> GateResult:
    p = ctx.project
    if p.is_sample:
        return GateResult.fail("[SAMPLE] projects can never pass an approval gate")
    if p.selected_topic_card_id is None:
        return GateResult.fail("no topic has been selected (Gate 1)")
    version = V.topic_version(p.selected_topic_card_id)
    if not _has_decision(ctx, "TOPIC", version, "SELECTED"):
        return GateResult.fail("there is no active owner selection for the chosen topic card")
    return GateResult(True, version=version)


def claims_sourced(ctx: GateContext) -> GateResult:
    pid = ctx.project.id
    claims = list(ctx.session.execute(select(Claim).where(Claim.project_id == pid)).scalars())
    if not claims:
        return GateResult.fail("the research ledger has no claims")
    reasons = []
    for c in claims:
        if c.excluded:
            continue
        read_sources = ctx.session.execute(
            select(Source.id)
            .join(ClaimSource, ClaimSource.source_id == Source.id)
            .where(ClaimSource.claim_id == c.id, Source.fetched_at.is_not(None))
        ).all()
        if not read_sources:
            reasons.append(f"claim {c.id} is not linked to any source that was actually fetched and read")
    return GateResult(not reasons, reasons)


def fact_check_clean(ctx: GateContext) -> GateResult:
    base = claims_sourced(ctx)
    if not base.ok:
        return base
    claims = list(ctx.session.execute(select(Claim).where(Claim.project_id == ctx.project.id)).scalars())
    reasons = []
    for c in claims:
        if c.verdict not in VALID_VERDICTS:
            reasons.append(f"claim {c.id} has not been fact-checked")
        elif c.verdict in ("UNVERIFIED", "FALSE") and not c.excluded:
            reasons.append(f"claim {c.id} is {c.verdict} and must be removed or rewritten")
        elif c.verdict == "PARTIALLY_SUPPORTED" and not c.excluded and not (c.reviewer_note or "").strip():
            reasons.append(f"claim {c.id} is PARTIALLY SUPPORTED and needs a reviewer note")
    if not any(c.verdict in USABLE_WITHOUT_NOTE | {"PARTIALLY_SUPPORTED"} and not c.excluded for c in claims):
        reasons.append("no usable claims are left after fact-checking")
    return GateResult(not reasons, reasons)


def script_draft(ctx: GateContext) -> GateResult:
    clean = fact_check_clean(ctx)
    if not clean.ok:
        return clean
    script = V.latest_script(ctx.session, ctx.project.id)
    if script is None:
        return GateResult.fail("no script draft exists")
    return GateResult(True, version=V.script_version_key(script))


def script_ready_for_review(ctx: GateContext) -> GateResult:
    draft = script_draft(ctx)
    if not draft.ok:
        return draft
    if _has_decision(ctx, "SCRIPT", draft.version, "CHANGES_REQUESTED"):
        return GateResult.fail("the owner requested changes to this script version; a new version is needed")
    return draft


def script_approved(ctx: GateContext) -> GateResult:
    if ctx.project.is_sample:
        return GateResult.fail("[SAMPLE] projects can never pass an approval gate")
    script = V.latest_script(ctx.session, ctx.project.id)
    if script is None:
        return GateResult.fail("no script exists")
    if script.is_sample:
        return GateResult.fail("[SAMPLE] scripts can never be approved")
    key = V.script_version_key(script)
    if not _has_decision(ctx, "SCRIPT", key, "APPROVED"):
        return GateResult.fail(f"the latest script (v{script.version}) has no owner approval (Gate 2)")
    return GateResult(True, version=key)


def narration_ready(ctx: GateContext) -> GateResult:
    approved = script_approved(ctx)
    if not approved.ok:
        return approved
    art = V.current_artifact(ctx.session, ctx.project.id, "narration_audio")
    if art is None:
        return GateResult.fail("no narration audio has been produced")
    problem = V.verify_artifact_on_disk(art)
    if problem:
        return GateResult.fail(problem)
    return approved


def videos_rendered(ctx: GateContext) -> GateResult:
    approved = script_approved(ctx)
    if not approved.ok:
        return approved
    reasons = []
    for kind in V.FINAL_VIDEO_KINDS:
        art = V.current_artifact(ctx.session, ctx.project.id, kind)
        if art is None:
            reasons.append(f"no rendered {kind} file")
            continue
        problem = V.verify_artifact_on_disk(art)
        if problem:
            reasons.append(problem)
    return GateResult(not reasons, reasons)


def qc_passed(ctx: GateContext) -> GateResult:
    rendered = videos_rendered(ctx)
    if not rendered.ok:
        return rendered
    reasons = []
    for kind in V.FINAL_VIDEO_KINDS:
        art = V.current_artifact(ctx.session, ctx.project.id, kind)
        report = ctx.session.execute(
            select(QCReport)
            .where(QCReport.project_id == ctx.project.id, QCReport.video_sha256 == art.sha256)
            .order_by(QCReport.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if report is None:
            reasons.append(f"no QC report for the current {kind} file")
        elif report.overall not in ("PASS", "WARNING"):
            reasons.append(f"QC for {kind} is {report.overall}")
    return GateResult(not reasons, reasons)


def review_email_sent(ctx: GateContext) -> GateResult:
    qc = qc_passed(ctx)
    if not qc.ok:
        return qc
    bundle = V.current_final_bundle(ctx.session, ctx.project)
    if bundle.key is None:
        return GateResult.fail(*bundle.problems)
    sent = ctx.session.execute(
        select(Notification.id).where(
            Notification.project_id == ctx.project.id,
            Notification.gate == "FINAL",
            Notification.bound_version == bundle.key,
            Notification.status == "SENT",
        )
    ).first()
    if not sent:
        return GateResult.fail("the review email for this exact video/metadata/thumbnail has not been SENT")
    return GateResult(True, version=bundle.key)


def _final_decision(ctx: GateContext, decision: str) -> GateResult:
    if ctx.project.is_sample:
        return GateResult.fail("[SAMPLE] projects can never be approved or uploaded")
    bundle = V.current_final_bundle(ctx.session, ctx.project)
    if bundle.key is None:
        return GateResult.fail(*bundle.problems)
    if bundle.is_sample:
        return GateResult.fail("the review package contains [SAMPLE] material and can never be approved")
    if not _has_decision(ctx, "FINAL", bundle.key, decision):
        return GateResult.fail(f"no active owner decision {decision} for the current video/metadata/thumbnail (Gate 3)")
    return GateResult(True, version=bundle.key)


def final_approved(ctx: GateContext) -> GateResult:
    approved = _final_decision(ctx, "APPROVED")
    if not approved.ok:
        return approved
    qc = qc_passed(ctx)  # also re-checks script approval and files on disk
    if not qc.ok:
        return qc
    return approved


def _current_approval(ctx: GateContext, version: str) -> Optional[Decision]:
    for d in _active_decisions(ctx, "FINAL", version):
        if d.decision == "APPROVED":
            return d
    return None


def upload_allowed(ctx: GateContext) -> GateResult:
    """Keyed on the video FILE hash, not the review bundle: the same MP4 can never
    be uploaded twice, even after a restart and a fresh approval in a new round."""
    approved = final_approved(ctx)
    if not approved.ok:
        return approved
    bundle = V.current_final_bundle(ctx.session, ctx.project)
    reasons = []
    for kind, sha in bundle.video_hashes.items():
        done = ctx.session.execute(
            select(Upload).where(Upload.video_sha256 == sha, Upload.status == "UPLOADED")
        ).scalar_one_or_none()
        if done is not None:
            reasons.append(f"this {kind} file was already uploaded (YouTube id {done.youtube_video_id})")
    return GateResult(not reasons, reasons, version=approved.version)


def _real_upload(ctx: GateContext, upload: Upload) -> list[str]:
    reasons = []
    if upload.status != "UPLOADED" or not (upload.youtube_video_id or "").strip():
        reasons.append("YouTube has not returned a real video ID for this upload")
    if upload.channel_handle_verified != ctx.env.youtube_channel_handle:
        reasons.append(
            f"upload channel {upload.channel_handle_verified!r} is not the verified channel {ctx.env.youtube_channel_handle}"
        )
    allowed = {"private", "unlisted"} | ({"public"} if ctx.studio.public_publishing_enabled else set())
    if upload.privacy not in allowed:
        reasons.append(f"privacy {upload.privacy!r} is not allowed (public publishing is OFF)")
    return reasons


def uploaded(ctx: GateContext) -> GateResult:
    approved = final_approved(ctx)
    if not approved.ok:
        return approved
    decision = _current_approval(ctx, approved.version)
    bundle = V.current_final_bundle(ctx.session, ctx.project)
    reasons = []
    for kind, sha in bundle.video_hashes.items():
        up = ctx.session.execute(select(Upload).where(Upload.video_sha256 == sha)).scalar_one_or_none()
        if up is None:
            reasons.append(f"no upload record for the approved {kind}")
            continue
        if decision is None or up.decision_id != decision.id:
            reasons.append(f"the {kind} upload was not authorised by the current approval")
        reasons.extend(f"{kind}: {r}" for r in _real_upload(ctx, up))
    return GateResult(not reasons, reasons, version=approved.version)


def _authorising_approval_was_valid(ctx: GateContext, up: Upload) -> bool:
    """The decision recorded on the upload row must be an owner APPROVED decision
    for a bundle containing this exact file. It may since have been CANCELLED by
    a restart (the upload really happened), but never CONFLICTED."""
    d = ctx.session.get(Decision, up.decision_id)
    return (
        d is not None
        and d.project_id == ctx.project.id
        and d.gate == "FINAL"
        and d.decision == "APPROVED"
        and d.via != "auto_select"
        and d.status in ("ACTIVE", "CANCELLED")
        and d.bound_version == up.bound_version
        and f"{up.video_kind}:{up.video_sha256}" in d.bound_version
    )


def upload_done_for_archive(ctx: GateContext) -> GateResult:
    """Archiving may also be entered by a restart, so it re-proves the chain:
    a real upload of each format, each authorised by an owner approval."""
    if ctx.project.is_sample:
        return GateResult.fail("[SAMPLE] projects are never uploaded or archived as published")
    ups = list(
        ctx.session.execute(
            select(Upload).where(Upload.project_id == ctx.project.id, Upload.status == "UPLOADED")
        ).scalars()
    )
    good = {up.video_kind: up for up in ups if not _real_upload(ctx, up) and _authorising_approval_was_valid(ctx, up)}
    missing = [k for k in V.FINAL_VIDEO_KINDS if k not in good]
    if missing:
        return GateResult.fail(f"no real, owner-approved YouTube upload exists for: {', '.join(missing)}")
    return GateResult(True, version=good["video_long"].bound_version)


def archived(ctx: GateContext) -> GateResult:
    up = upload_done_for_archive(ctx)
    if not up.ok:
        return up
    rec = ctx.session.execute(
        select(ArchiveRecord).where(ArchiveRecord.project_id == ctx.project.id).order_by(ArchiveRecord.id.desc()).limit(1)
    ).scalar_one_or_none()
    if rec is None or not (rec.drive_folder_url or "").startswith("https://drive.google.com/"):
        return GateResult.fail("no real Google Drive archive folder has been recorded")
    return up


def no_gate(ctx: GateContext) -> GateResult:
    return GateResult(True)


GATES: dict[State, Callable[[GateContext], GateResult]] = {
    S.DAILY_RESEARCH_STARTED: no_gate,
    S.THREE_TOPICS_READY: three_cards,
    S.WAITING_FOR_TOPIC_SELECTION: three_cards,
    S.TOPIC_SELECTED: topic_selected,
    S.RESEARCH_IN_PROGRESS: topic_selected,
    S.FACT_CHECK_IN_PROGRESS: claims_sourced,
    S.SCRIPT_DRAFT_READY: script_draft,
    S.WAITING_FOR_SCRIPT_APPROVAL: script_ready_for_review,
    S.SCRIPT_APPROVED: script_approved,
    S.VOICE_IN_PROGRESS: script_approved,
    S.VIDEO_PRODUCTION_IN_PROGRESS: narration_ready,
    S.VIDEO_QC_IN_PROGRESS: videos_rendered,
    S.VIDEO_READY_FOR_HUMAN_REVIEW: qc_passed,
    S.WAITING_FOR_EMAIL_APPROVAL: review_email_sent,
    S.HUMAN_APPROVED: final_approved,
    S.CHANGES_REQUESTED: lambda ctx: _final_decision(ctx, "CHANGES_REQUESTED"),
    S.REJECTED: lambda ctx: _final_decision(ctx, "REJECTED"),
    S.READY_FOR_YOUTUBE_UPLOAD: upload_allowed,
    S.YOUTUBE_UPLOAD_IN_PROGRESS: upload_allowed,
    S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED: uploaded,
    S.ARCHIVING_IN_PROGRESS: upload_done_for_archive,
    S.COMPLETED: archived,
}
