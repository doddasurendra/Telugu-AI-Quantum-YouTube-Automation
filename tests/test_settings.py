from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.services.settings_store import SettingsRefused, get_studio_settings, update_studio_settings
from app.settings import EnvSettings, ScoringWeights, StudioSettings
from app.pipeline.states import State
from tests.helpers import SECRET


def test_defaults_match_owner_decisions():
    s = StudioSettings()
    assert s.daily_research_time == "07:00" and s.timezone == "Asia/Kolkata"
    assert s.topics_per_day == 3
    assert s.notification_channel == "email"
    assert s.production_mode == "faceless"
    assert s.default_upload_privacy == "private"
    assert s.public_publishing_enabled is False
    assert s.auto_select_topic_enabled is False
    assert s.kill_switch is False
    w = s.scoring_weights
    assert (w.recency, w.source_credibility, w.audience_relevance, w.novelty, w.telugu_explainability, w.channel_fit) == (25, 25, 20, 15, 10, 5)


def test_weights_must_add_up_to_100():
    with pytest.raises(ValidationError, match="add up to 100"):
        ScoringWeights(recency=30)
    ScoringWeights(recency=30, channel_fit=0)


@pytest.mark.parametrize(
    "payload",
    [
        {"final_approval_required": False},
        {"gate3_enabled": False},
        {"require_script_approval": False},
        {"auto_approve_final": True},
        {"auto_approve_script": True},
        {"notification_channel": "whatsapp"},
        {"notification_channels": ["email", "whatsapp"]},
        {"topics_per_day": 5},
        {"production_mode": "avatar"},
        {"default_upload_privacy": "public"},
    ],
)
def test_forbidden_settings_are_rejected(session, payload):
    with pytest.raises(ValidationError):
        update_studio_settings(session, payload, "owner")
    assert get_studio_settings(session) == StudioSettings()


@pytest.mark.parametrize(
    "payload",
    [
        {"daily_research_time": "7am"},
        {"daily_research_time": "24:00"},
        {"timezone": "Mars/Olympus"},
        {"max_cost_per_video_usd": 0},
        {"max_cost_per_video_usd": 50, "daily_budget_usd": 10},
        {"daily_budget_usd": 500, "monthly_budget_usd": 100},
        {"scoring_weights": {"novelty": 50}},
    ],
)
def test_invalid_values_rejected(session, payload):
    with pytest.raises(ValidationError):
        update_studio_settings(session, payload, "owner")


def test_valid_update_is_saved_and_audited(session):
    s = update_studio_settings(session, {"daily_research_time": "06:30", "scoring_weights": {"recency": 20, "channel_fit": 10}}, "owner")
    assert s.daily_research_time == "06:30"
    assert get_studio_settings(session).scoring_weights.recency == 20
    from app.db.models import AuditLog

    assert session.query(AuditLog).filter_by(event="settings.updated").count() == 1


def test_public_publishing_refused_before_successful_private_test(session):
    with pytest.raises(SettingsRefused, match="test upload"):
        update_studio_settings(session, {"public_publishing_enabled": True}, "owner")


def test_public_publishing_not_unlocked_by_sample_upload(new_flow, session):
    f = new_flow(is_sample=True)
    from app.db.models import Decision, Upload

    d = Decision(project_id=f.p.id, gate="FINAL", bound_version="x", decision="APPROVED", actor="?", via="dashboard")
    session.add(d)
    session.flush()
    session.add(Upload(project_id=f.p.id, video_kind="video_long", video_sha256="0" * 64, decision_id=d.id, bound_version="x",
                       status="UPLOADED", youtube_video_id="abc", privacy="private", channel_handle_verified="@SurendraTechVerse"))
    session.flush()
    with pytest.raises(SettingsRefused):
        update_studio_settings(session, {"public_publishing_enabled": True}, "owner")


def test_public_publishing_allowed_after_real_private_upload(flow, session):
    flow.run_to(State.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED)
    assert update_studio_settings(session, {"public_publishing_enabled": True}, "owner").public_publishing_enabled


def test_env_settings_localhost_only(tmp_path):
    with pytest.raises(ValidationError, match="localhost"):
        EnvSettings(_env_file=None, bind_host="0.0.0.0")


def test_env_settings_validate_handle_and_email():
    with pytest.raises(ValidationError):
        EnvSettings(_env_file=None, youtube_channel_handle="SurendraTechVerse")
    with pytest.raises(ValidationError):
        EnvSettings(_env_file=None, owner_email="not-an-email")


def test_env_ignores_local_dotenv_when_disabled():
    e = EnvSettings(_env_file=None)
    assert not e.admin_enabled and not e.action_links_enabled


def test_secrets_are_masked_in_repr():
    e = EnvSettings(_env_file=None, app_secret_key=SECRET)
    assert SECRET not in repr(e) and SECRET not in str(e.model_dump())
