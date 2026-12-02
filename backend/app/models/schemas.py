"""Data Models & Schemas

Typed Pydantic schemas representing the full domain model from Part A,
Section 5 and Part B requirements.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


class ContentPillar(str, Enum):
    AI_AGENTS_LLM = "AI Agents & LLMs"
    QUANTUM_COMPUTING = "Quantum Computing (QAOA/QUBO & Hardware)"
    AI_QUANTUM_APPS = "AI + Quantum Hybrid Applications"
    ROBOTICS_AUTOMATION = "Robotics & Automation"
    SEMICONDUCTORS_5G6G = "Semiconductors & 5G/6G Networks"


class StoryType(str, Enum):
    FREE_TOOLS = "Free tools and resources people don't know about"
    INDIA_JOBS = "AI and job market news in India (with real data)"
    TEAM_REPLACEMENT = "AI doing the work of an entire team (documented case)"
    TELUGU_LOCAL = "Telugu and regional technology angles"


class ClaimStatus(str, Enum):
    VERIFIED = "Verified"
    PARTIALLY_SUPPORTED = "Partially supported"
    DISPUTED = "Disputed"
    OPINION_ANALYSIS = "Opinion/analysis"
    UNVERIFIED = "Unverified"


class QCStatus(str, Enum):
    PASS = "PASS"
    WARNING = "WARNING"
    BLOCKED = "BLOCKED"


class CalibrationStatus(str, Enum):
    PENDING = "PENDING"
    PASS = "PASS"
    FAIL = "FAIL"


class ScoreBreakdown(BaseModel):
    recency: float = Field(..., ge=0, le=100)
    source_credibility: float = Field(..., ge=0, le=100)
    audience_relevance: float = Field(..., ge=0, le=100)
    novelty: float = Field(..., ge=0, le=100)
    explainability_telugu: float = Field(..., ge=0, le=100)
    channel_fit: float = Field(..., ge=0, le=100)
    total_score: float = Field(..., ge=0, le=100)


class TopicCandidate(BaseModel):
    id: str
    date: str
    pillar: ContentPillar
    story_type: StoryType
    title_telugu: str
    title_english: str
    hook: str
    summary: str
    trend_evidence: str
    giveaway_resource: str
    score: ScoreBreakdown
    source_urls: List[str]
    proposed_duration_sec: int = 480  # 8 minutes longform
    selection_status: str = "PENDING"  # PENDING, SELECTED, REJECTED
    selected_by: Optional[str] = None
    selected_at: Optional[str] = None
    is_mock: bool = True  # legacy generator only produces SAMPLE data (see docs/AUDIT.md)


class ResearchSource(BaseModel):
    id: str
    url: str
    title: str
    publisher: str
    publication_date: str
    access_date: str
    source_type: str  # paper, official_doc, news, university
    relevant_passage: str
    credibility_notes: str
    license_or_usage: str = "Public reference"
    is_mock: bool = True


class Claim(BaseModel):
    id: str
    project_id: str
    claim_text: str
    status: ClaimStatus
    supporting_source_ids: List[str]
    conflicting_evidence: Optional[str] = None
    reviewer_notes: Optional[str] = None
    is_mock: bool = True


class SceneNarration(BaseModel):
    scene_id: int
    time_start: float
    time_end: float
    spoken_telugu: str
    screen_text_english: str
    visual_component: str
    b_roll_suggestion: Optional[str] = None
    pronunciation_notes: Optional[str] = None


class ScriptVersion(BaseModel):
    id: str
    project_id: str
    version_number: int
    audio_language: str = "te"
    text_language: str = "en"
    title_telugu: str
    title_english: str
    full_narration_telugu: str
    scenes: List[SceneNarration]
    subtitles_telugu: str
    subtitles_english: str
    pronunciation_dict: Dict[str, str] = {}
    is_locked: bool = False
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    is_mock: bool = True


class PresenterLook(BaseModel):
    id: str
    name: str  # Look 1: Studio, Look 2: Casual Tech, etc.
    framing: str
    background: str
    clothing_style: str
    preview_url: str
    is_approved: bool = True


class PresenterProfile(BaseModel):
    id: str
    owner_name: str
    voice_profile_id: str
    voice_name: str
    consent_confirmed: bool = True
    active_look_id: str
    available_looks: List[PresenterLook] = []
    calibration_status: CalibrationStatus = CalibrationStatus.PENDING
    calibration_notes: Optional[str] = None


class VideoPlan(BaseModel):
    id: str
    project_code: str
    duration_sec: float
    aspect_ratio: str = "16:9"
    scenes: List[Dict[str, Any]]
    components_manifest: List[str]
    audio_ducking_db: float = -18.0
    target_lufs: float = -14.0


class QCReport(BaseModel):
    """Measured values are Optional: None means NOT MEASURED. Never default to a
    passing number (pre-M1 code hardcoded -14.1 LUFS / 96.5 lip-sync)."""
    id: str
    video_render_id: str
    file_exists: bool = False
    file_playable: Optional[bool] = None
    duration_match: Optional[bool] = None
    stt_deviation_pct: Optional[float] = None
    loudness_lufs: Optional[float] = None
    clipping_detected: Optional[bool] = None
    lip_sync_match_score: Optional[float] = None
    subtitles_aligned: Optional[bool] = None
    unsupported_claims_found: Optional[int] = None
    black_frames_count: Optional[int] = None
    overall_status: QCStatus = QCStatus.BLOCKED
    details: List[Dict[str, Any]] = []


class VideoRender(BaseModel):
    id: str
    project_id: str
    project_code: str
    script_version_id: str
    output_path: Optional[str] = None
    file_hash: Optional[str] = None  # SHA-256 of actual file bytes; None if no file
    duration_sec: float
    resolution: str = "1920x1080"
    fps: int = 30
    qc_report: Optional[QCReport] = None
    qc_status: QCStatus = QCStatus.BLOCKED
    is_mock: bool = True
    cost_usd: float = 0.0


class DeliveryPackage(BaseModel):
    project_code: str
    video_id: str
    title: str
    description: str
    pinned_comment: str
    free_resource_title: str
    free_resource_url: str
    notion_guide_url: Optional[str] = None
    tags: List[str] = []
    hashtags: List[str] = []


class PublishRecord(BaseModel):
    id: str
    project_code: str
    platform: str = "YOUTUBE"
    video_render_id: str
    remote_video_id: str = ""
    url: str = ""
    title: str
    visibility: str = "private"
    status: str = "PENDING"
    scheduled_time: Optional[str] = None
    published_time: Optional[str] = None


class AnalyticsSnapshot(BaseModel):
    id: str
    video_id: str
    project_code: str
    date_recorded: str
    views: int
    watch_time_hours: float
    avg_view_duration_sec: float
    retention_pct: float
    ctr_pct: float
    likes: int
    comments: int
    subscribers_gained: int


class LeadRecord(BaseModel):
    id: str
    project_code: str
    viewer_handle: str
    comment_text: str
    keyword: str = "FREE"
    resource_delivered: bool = False
    delivery_channel: str = "PINNED_LINK"  # Safe compliant default
    created_at: str
