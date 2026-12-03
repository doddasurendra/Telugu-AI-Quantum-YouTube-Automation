"""What exactly is the owner approving? Current versions and hashes, read from the DB
and (for media) re-hashed from disk so a changed file is always noticed."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Artifact, MetadataVersion, Project, ScriptVersion, TopicCard

FINAL_VIDEO_KINDS = ("video_long", "video_short")


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def topic_version(card_id: int) -> str:
    return f"card:{card_id}"


def latest_script(session: Session, project_id: int) -> Optional[ScriptVersion]:
    return session.execute(
        select(ScriptVersion).where(ScriptVersion.project_id == project_id).order_by(ScriptVersion.version.desc()).limit(1)
    ).scalar_one_or_none()


def script_version_key(script: ScriptVersion) -> str:
    return f"script:v{script.version}:{script.content_sha256}"


def current_artifact(session: Session, project_id: int, kind: str) -> Optional[Artifact]:
    return session.execute(
        select(Artifact)
        .where(Artifact.project_id == project_id, Artifact.kind == kind, Artifact.superseded.is_(False))
        .order_by(Artifact.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def latest_metadata(session: Session, project_id: int) -> Optional[MetadataVersion]:
    return session.execute(
        select(MetadataVersion)
        .where(MetadataVersion.project_id == project_id)
        .order_by(MetadataVersion.version.desc())
        .limit(1)
    ).scalar_one_or_none()


def verify_artifact_on_disk(artifact: Artifact) -> Optional[str]:
    """Return a problem description, or None if the file exists and matches its recorded hash."""
    p = Path(artifact.path)
    if not p.is_file():
        return f"{artifact.kind} file is missing on disk: {artifact.path}"
    actual = sha256_file(p)
    if actual != artifact.sha256:
        return f"{artifact.kind} file changed on disk after it was recorded (hash {actual[:12]} != {artifact.sha256[:12]})"
    return None


@dataclass
class FinalBundle:
    """Video file hashes + metadata version + thumbnail hash, plus the review round."""

    key: Optional[str]
    problems: list[str] = field(default_factory=list)
    is_sample: bool = False
    video_hashes: dict[str, str] = field(default_factory=dict)


def current_final_bundle(session: Session, project: Project, verify_files: bool = True) -> FinalBundle:
    problems: list[str] = []
    is_sample = project.is_sample
    parts: list[str] = []
    hashes: dict[str, str] = {}
    for kind in FINAL_VIDEO_KINDS + ("thumbnail",):
        art = current_artifact(session, project.id, kind)
        if art is None:
            problems.append(f"no current {kind}")
            continue
        is_sample = is_sample or art.is_sample
        if verify_files:
            problem = verify_artifact_on_disk(art)
            if problem:
                problems.append(problem)
        parts.append(f"{kind}:{art.sha256}")
        if kind in FINAL_VIDEO_KINDS:
            hashes[kind] = art.sha256
    meta = latest_metadata(session, project.id)
    if meta is None:
        problems.append("no metadata version")
    else:
        is_sample = is_sample or meta.is_sample
        parts.append(f"metadata:v{meta.version}:{meta.content_sha256}")
    if problems:
        return FinalBundle(key=None, problems=problems, is_sample=is_sample, video_hashes=hashes)
    key = f"round:{project.review_round}|" + "|".join(parts)
    return FinalBundle(key=key, problems=[], is_sample=is_sample, video_hashes=hashes)


def project_cards(session: Session, project_id: int) -> list[TopicCard]:
    return list(
        session.execute(select(TopicCard).where(TopicCard.project_id == project_id).order_by(TopicCard.rank)).scalars()
    )
