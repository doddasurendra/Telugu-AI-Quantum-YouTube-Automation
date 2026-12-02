"""Relational schema (SQLAlchemy 2.0). Portable SQLite <-> PostgreSQL.

Implements Part A §5 data model plus project/state, audit, agent-run,
notification and nonce tables required by Parts B11, D3-D6.
Schema changes go through Alembic migrations in `backend/migrations/`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    production_mode: Mapped[str] = mapped_column(String(20), default="FACELESS")
    state: Mapped[str] = mapped_column(String(48), index=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    topic_candidate_id: Mapped[Optional[str]] = mapped_column(ForeignKey("topic_candidates.id"), nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True, nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class StateTransition(Base):
    __tablename__ = "state_transitions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    from_state: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    to_state: Mapped[str] = mapped_column(String(48))
    actor: Mapped[str] = mapped_column(String(120))
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    output_artifact: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TopicCandidate(Base):
    __tablename__ = "topic_candidates"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    run_date: Mapped[str] = mapped_column(String(10), index=True)
    pillar: Mapped[str] = mapped_column(String(80))
    story_type: Mapped[str] = mapped_column(String(40))
    title_te: Mapped[str] = mapped_column(Text)
    title_en: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    hook: Mapped[str] = mapped_column(Text)
    viewer_benefit: Mapped[str] = mapped_column(Text, default="")
    proposed_angle: Mapped[str] = mapped_column(Text, default="")
    trend_evidence: Mapped[list] = mapped_column(JSON, default=list)
    score_components: Mapped[dict] = mapped_column(JSON, default=dict)
    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    source_ids: Mapped[list] = mapped_column(JSON, default=list)
    free_resource_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    proposed_duration_sec: Mapped[int] = mapped_column(Integer, default=480)
    selection_status: Mapped[str] = mapped_column(String(16), default="PENDING")
    selection_mode: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # MANUAL | AUTO
    selected_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    selected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)


class ResearchSource(Base):
    __tablename__ = "research_sources"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(200))
    publication_date: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    access_date: Mapped[str] = mapped_column(String(10))
    source_type: Mapped[str] = mapped_column(String(40))
    relevant_passage: Mapped[str] = mapped_column(Text, default="")
    credibility_notes: Mapped[str] = mapped_column(Text, default="")
    rights_notes: Mapped[str] = mapped_column(Text, default="")
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    claim_text: Mapped[str] = mapped_column(Text)
    # VERIFIED | PARTIALLY_SUPPORTED | DISPUTED | OPINION_ANALYSIS | UNVERIFIED | REJECTED
    status: Mapped[str] = mapped_column(String(24), default="UNVERIFIED")
    supporting_source_ids: Mapped[list] = mapped_column(JSON, default=list)
    conflicting_evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # B2: provenance for numbers
    number_unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    geography: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    methodology: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_by_agent: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)


class ScriptVersion(Base):
    __tablename__ = "script_versions"
    __table_args__ = (UniqueConstraint("project_id", "version_number"),)
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    version_number: Mapped[int] = mapped_column(Integer)
    audio_language: Mapped[str] = mapped_column(String(8), default="te")
    screen_text_language: Mapped[str] = mapped_column(String(8), default="en")
    script_text: Mapped[str] = mapped_column(Text)
    scene_manifest: Mapped[list] = mapped_column(JSON, default=list)
    content_sha256: Mapped[str] = mapped_column(String(64))
    approval_status: Mapped[str] = mapped_column(String(16), default="DRAFT")  # DRAFT|IN_REVIEW|APPROVED|SUPERSEDED|REJECTED
    approved_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MediaAsset(Base):
    __tablename__ = "media_assets"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    asset_type: Mapped[str] = mapped_column(String(24))  # voice_sample|photo|broll|music|sfx|image|thumbnail
    storage_path: Mapped[str] = mapped_column(Text)
    creator_provider: Mapped[str] = mapped_column(String(120), default="")
    license: Mapped[str] = mapped_column(String(120), default="UNKNOWN")  # UNKNOWN blocks use
    consent_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    retention_policy: Mapped[str] = mapped_column(String(60), default="")
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reuse_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VideoRender(Base):
    __tablename__ = "video_renders"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    script_version_id: Mapped[str] = mapped_column(ForeignKey("script_versions.id"))
    render_version: Mapped[int] = mapped_column(Integer, default=1)
    output_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # hash of actual file bytes
    # Final approval binds to video + metadata + thumbnail (Gate 3 / D4).
    metadata_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    thumbnail_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    duration_sec: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    resolution: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    aspect_ratio: Mapped[str] = mapped_column(String(8), default="16:9")
    qc_status: Mapped[str] = mapped_column(String(12), default="NOT_RUN")  # NOT_RUN|PASS|WARNING|BLOCKED
    provider_job_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QCReport(Base):
    __tablename__ = "qc_reports"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    render_id: Mapped[str] = mapped_column(ForeignKey("video_renders.id"), index=True)
    render_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    overall_status: Mapped[str] = mapped_column(String(12))
    checks: Mapped[list] = mapped_column(JSON, default=list)  # [{name, status, measured, threshold, evidence}]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    stage: Mapped[str] = mapped_column(String(24))  # TOPIC|SCRIPT|AVATAR_SAMPLE|FINAL_VIDEO
    object_type: Mapped[str] = mapped_column(String(24))
    object_id: Mapped[str] = mapped_column(String(48))
    object_version: Mapped[str] = mapped_column(String(128))  # script sha / video sha + metadata version
    decision: Mapped[str] = mapped_column(String(20))  # APPROVE|REJECT|REQUEST_CHANGES
    reviewer: Mapped[str] = mapped_column(String(120))
    via_channel: Mapped[str] = mapped_column(String(16))  # DASHBOARD|EMAIL|WHATSAPP
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    invalidated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PublishRecord(Base):
    __tablename__ = "publish_records"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    render_id: Mapped[str] = mapped_column(ForeignKey("video_renders.id"), index=True)
    platform: Mapped[str] = mapped_column(String(16), default="YOUTUBE")
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    channel_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    remote_video_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_version: Mapped[str] = mapped_column(String(64))
    visibility: Mapped[str] = mapped_column(String(12), default="private")
    scheduled_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    api_response: Mapped[dict] = mapped_column(JSON, default=dict)


class AnalyticsSnapshot(Base):
    __tablename__ = "analytics_snapshots"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    remote_video_id: Mapped[str] = mapped_column(String(64), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(60))  # provenance, e.g. "youtubeAnalytics.v2 reports.query"


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(120))
    agent_role: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    object_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    object_id: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[Optional[str]] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    agent_role: Mapped[str] = mapped_column(String(40))
    config_version: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(16), default="PENDING")  # PENDING|RUNNING|SUCCEEDED|FAILED|DEAD_LETTER
    input_ref: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_ref: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[Optional[str]] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(16))  # IN_APP|EMAIL|WHATSAPP
    kind: Mapped[str] = mapped_column(String(40))
    object_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="PENDING")  # PENDING|SENT|DELIVERED|FAILED|NOT_CONFIGURED
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UsedNonce(Base):
    """Consumed action-token nonces (replay protection)."""
    __tablename__ = "used_nonces"
    nonce: Mapped[str] = mapped_column(String(40), primary_key=True)
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SettingOverride(Base):
    """Runtime-editable settings (schedule, pillars, ...) with audit."""
    __tablename__ = "setting_overrides"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_by: Mapped[str] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
