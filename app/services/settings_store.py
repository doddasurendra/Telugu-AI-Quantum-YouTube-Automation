"""Load and save the owner-editable StudioSettings (one row in the DB)."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Project, StudioSettingsRow, Upload
from app.services.audit import audit
from app.settings import StudioSettings


class SettingsRefused(Exception):
    pass


def get_studio_settings(session: Session) -> StudioSettings:
    row = session.get(StudioSettingsRow, 1)
    if row is None:
        return StudioSettings()
    return StudioSettings.model_validate_json(row.settings_json)


def _has_successful_test_upload(session: Session) -> bool:
    stmt = (
        select(Upload.id)
        .join(Project, Project.id == Upload.project_id)
        .where(
            Upload.status == "UPLOADED",
            Upload.youtube_video_id.is_not(None),
            Upload.youtube_video_id != "",
            Upload.privacy.in_(["private", "unlisted"]),
            Upload.channel_handle_verified.is_not(None),
            Project.is_sample.is_(False),
        )
        .limit(1)
    )
    return session.execute(stmt).first() is not None


def update_studio_settings(session: Session, patch: dict[str, Any], actor: str) -> StudioSettings:
    """Merge ``patch`` into current settings, validate the whole result, save, audit.

    Raises pydantic.ValidationError for invalid values / unknown keys and
    SettingsRefused for rule violations that need database state.
    """
    current = get_studio_settings(session)
    merged = current.model_dump()
    for key, value in patch.items():
        if key == "scoring_weights" and isinstance(value, dict):
            merged["scoring_weights"] = {**merged["scoring_weights"], **value}
        else:
            merged[key] = value  # unknown keys are rejected by extra="forbid" below
    new = StudioSettings.model_validate(merged)

    if new.public_publishing_enabled and not current.public_publishing_enabled:
        if not _has_successful_test_upload(session):
            raise SettingsRefused(
                "Public publishing can only be turned on after a successful private or unlisted "
                "test upload to the verified channel (YouTube returned a real video ID)."
            )

    changes = {k: {"old": v, "new": new.model_dump()[k]} for k, v in current.model_dump().items() if new.model_dump()[k] != v}
    row = session.get(StudioSettingsRow, 1)
    if row is None:
        row = StudioSettingsRow(id=1, settings_json=new.model_dump_json(), updated_by=actor)
        session.add(row)
    else:
        row.settings_json = new.model_dump_json()
        row.updated_by = actor
    audit(session, actor, "settings.updated", changes=json.loads(json.dumps(changes, default=str)))
    return new
