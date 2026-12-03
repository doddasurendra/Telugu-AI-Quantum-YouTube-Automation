"""Test helpers: a tiny driver that produces the DB rows (and real files on disk)
each gate expects, so tests can walk a project along the pipeline.

Everything here is test-only data inside a temporary folder.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select, update

from app.db.models import (
    ArchiveRecord,
    Artifact,
    Claim,
    ClaimSource,
    Decision,
    MetadataVersion,
    Notification,
    Project,
    QCReport,
    ScriptVersion,
    Source,
    TopicCard,
    Upload,
)
from app.db.session import utcnow
from app.pipeline import versions as V
from app.pipeline.decisions import record_decision
from app.pipeline.state_machine import StateMachine
from app.pipeline.states import State
from app.settings import EnvSettings

S = State
ADMIN = "test-admin-token-0123456789abcdef"
SECRET = "test-secret-key-0123456789abcdef0123456789"
HAPPY_PATH = [
    S.THREE_TOPICS_READY,
    S.WAITING_FOR_TOPIC_SELECTION,
    S.TOPIC_SELECTED,
    S.RESEARCH_IN_PROGRESS,
    S.FACT_CHECK_IN_PROGRESS,
    S.SCRIPT_DRAFT_READY,
    S.WAITING_FOR_SCRIPT_APPROVAL,
    S.SCRIPT_APPROVED,
    S.VOICE_IN_PROGRESS,
    S.VIDEO_PRODUCTION_IN_PROGRESS,
    S.VIDEO_QC_IN_PROGRESS,
    S.VIDEO_READY_FOR_HUMAN_REVIEW,
    S.WAITING_FOR_EMAIL_APPROVAL,
    S.HUMAN_APPROVED,
    S.READY_FOR_YOUTUBE_UPLOAD,
    S.YOUTUBE_UPLOAD_IN_PROGRESS,
    S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED,
    S.ARCHIVING_IN_PROGRESS,
    S.COMPLETED,
]


def make_env(tmp_path: Path, **overrides) -> EnvSettings:
    base = dict(
        _env_file=None,
        database_url=f"sqlite:///{(tmp_path / 'studio.db').as_posix()}",
        data_dir=tmp_path,
        admin_token=ADMIN,
        app_secret_key=SECRET,
        allowed_hosts=["testserver", "127.0.0.1", "localhost"],
        log_json=True,
    )
    base.update(overrides)
    return EnvSettings(**base)


class Flow:
    def __init__(self, sm: StateMachine, project: Project, media_dir: Path):
        self.sm = sm
        self.s = sm.session
        self.p = project
        self.media = media_dir
        self.media.mkdir(parents=True, exist_ok=True)
        self._n = 0

    # --- data producers (what agents will do in later milestones) ---------------
    def add_cards(self, urls: list[str] | None = None, story_type: str = "Explainer", n: int = 3) -> list[TopicCard]:
        cards = []
        for i in range(n):
            c = TopicCard(
                project_id=self.p.id, rank=i + 1, title=f"Topic {i + 1}", summary="s", story_type=story_type,
                source_urls_json=json.dumps(urls if urls is not None else [f"https://example.org/news/{i}"]),
                scores_json="{}", total_score=80 - i, is_sample=self.p.is_sample,
            )
            self.s.add(c)
            cards.append(c)
        self.s.flush()
        return cards

    def select(self, idx: int = 0, via: str = "dashboard"):
        card = V.project_cards(self.s, self.p.id)[idx]
        return record_decision(self.sm, self.p, gate="TOPIC", decision="SELECTED", bound_version=V.topic_version(card.id), actor="owner", via=via)

    def research(self, fetched: bool = True) -> Claim:
        src = Source(project_id=self.p.id, url="https://example.org/paper", publisher="Example", reliability="high",
                     is_primary=True, fetched_at=utcnow() if fetched else None)
        claim = Claim(project_id=self.p.id, text="A measured fact", number="5", unit="qubits")
        self.s.add_all([src, claim])
        self.s.flush()
        self.s.add(ClaimSource(claim_id=claim.id, source_id=src.id))
        self.s.flush()
        return claim

    def fact_check(self, verdict: str = "VERIFIED", note: str | None = None, excluded: bool = False) -> None:
        self.s.execute(update(Claim).where(Claim.project_id == self.p.id).values(verdict=verdict, reviewer_note=note, excluded=excluded))

    def add_script(self, text: str | None = None, is_sample: bool = False) -> ScriptVersion:
        latest = V.latest_script(self.s, self.p.id)
        version = (latest.version + 1) if latest else 1
        content = json.dumps({"narration_te": text or f"script v{version}"})
        sv = ScriptVersion(project_id=self.p.id, version=version, content_json=content,
                           content_sha256=V.sha256_text(content), is_sample=is_sample, created_by="test")
        self.s.add(sv)
        self.s.flush()
        return sv

    def decide_script(self, decision: str = "APPROVED"):
        key = V.script_version_key(V.latest_script(self.s, self.p.id))
        return record_decision(self.sm, self.p, gate="SCRIPT", decision=decision, bound_version=key, actor="owner", via="dashboard")

    def add_file(self, kind: str, content: bytes | None = None, is_sample: bool = False) -> Artifact:
        self._n += 1
        data = content if content is not None else f"{kind}-{self._n}".encode()
        path = self.media / f"{kind}-{self._n}.bin"
        path.write_bytes(data)
        self.s.execute(update(Artifact).where(Artifact.project_id == self.p.id, Artifact.kind == kind).values(superseded=True))
        art = Artifact(project_id=self.p.id, kind=kind, path=str(path), sha256=V.sha256_file(path), size_bytes=len(data), is_sample=is_sample)
        self.s.add(art)
        self.s.flush()
        return art

    def add_videos(self):
        self.add_file("video_long")
        self.add_file("video_short")

    def add_qc(self, overall: str = "PASS"):
        for kind in V.FINAL_VIDEO_KINDS:
            art = V.current_artifact(self.s, self.p.id, kind)
            self.s.add(QCReport(project_id=self.p.id, video_sha256=art.sha256, overall=overall, checks_json="{}"))
        self.s.flush()

    def add_meta(self, is_sample: bool = False) -> MetadataVersion:
        latest = V.latest_metadata(self.s, self.p.id)
        version = (latest.version + 1) if latest else 1
        content = json.dumps({"title": f"t{version}"})
        m = MetadataVersion(project_id=self.p.id, version=version, content_json=content, content_sha256=V.sha256_text(content), is_sample=is_sample)
        self.s.add(m)
        self.s.flush()
        return m

    def bundle_key(self) -> str | None:
        return V.current_final_bundle(self.s, self.p).key

    def send_review(self, status: str = "SENT") -> Notification:
        n = Notification(project_id=self.p.id, gate="FINAL", channel="email", bound_version=self.bundle_key(), status=status,
                         sent_at=utcnow() if status == "SENT" else None)
        self.s.add(n)
        self.s.flush()
        return n

    def decide_final(self, decision: str = "APPROVED"):
        return record_decision(self.sm, self.p, gate="FINAL", decision=decision, bound_version=self.bundle_key(), actor="owner", via="dashboard")

    def upload(self, video_id: str = "vid", privacy: str = "private", handle: str = "@SurendraTechVerse") -> list[Upload]:
        """One upload row per video file, authorised by the current active approval."""
        key = self.bundle_key()
        decision = self.s.execute(
            select(Decision).where(Decision.project_id == self.p.id, Decision.gate == "FINAL", Decision.bound_version == key,
                                   Decision.decision == "APPROVED", Decision.status == "ACTIVE")
        ).scalar_one()
        rows = []
        for kind in V.FINAL_VIDEO_KINDS:
            art = V.current_artifact(self.s, self.p.id, kind)
            u = Upload(project_id=self.p.id, video_kind=kind, video_sha256=art.sha256, decision_id=decision.id, bound_version=key,
                       status="UPLOADED", youtube_video_id=f"{video_id}{kind[-4:]}" if video_id else "", privacy=privacy,
                       channel_handle_verified=handle)
            self.s.add(u)
            rows.append(u)
        self.s.flush()
        return rows

    def archive(self, url: str = "https://drive.google.com/drive/folders/abc"):
        self.s.add(ArchiveRecord(project_id=self.p.id, drive_folder_url=url))
        self.s.flush()

    # --- driving ------------------------------------------------------------------
    PREP = {
        S.THREE_TOPICS_READY: lambda f: f.add_cards(),
        S.TOPIC_SELECTED: lambda f: f.select(),
        S.FACT_CHECK_IN_PROGRESS: lambda f: f.research(),
        S.SCRIPT_DRAFT_READY: lambda f: (f.fact_check(), f.add_script()),
        S.SCRIPT_APPROVED: lambda f: f.decide_script(),
        S.VIDEO_PRODUCTION_IN_PROGRESS: lambda f: f.add_file("narration_audio"),
        S.VIDEO_QC_IN_PROGRESS: lambda f: f.add_videos(),
        S.VIDEO_READY_FOR_HUMAN_REVIEW: lambda f: f.add_qc(),
        S.WAITING_FOR_EMAIL_APPROVAL: lambda f: (f.add_file("thumbnail"), f.add_meta(), f.send_review()),
        S.HUMAN_APPROVED: lambda f: f.decide_final(),
        S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED: lambda f: f.upload(),
        S.COMPLETED: lambda f: f.archive(),
    }

    def step(self, target: State, prep: bool = True):
        if prep and target in self.PREP:
            self.PREP[target](self)
        return self.sm.transition(self.p, target, actor="test", reason=f"to {target.value}")

    def run_to(self, target: State):
        start = HAPPY_PATH.index(State(self.p.state)) + 1 if State(self.p.state) in HAPPY_PATH else 0
        for st in HAPPY_PATH[start:]:
            self.step(st)
            if st is target:
                return
        raise AssertionError(f"{target} not on the happy path after {self.p.state}")
