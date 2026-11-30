"""Unit tests for Email Service and 1-Click Action Tokens"""

import pytest
from backend.app.services.email_service import email_service
from backend.app.core.config import settings


def test_action_token_generation_and_verification():
    token = email_service.generate_action_token("approve_video", "ASTRA-2026-001")
    assert len(token) == 16
    assert email_service.verify_action_token(token, "approve_video", "ASTRA-2026-001") is True
    # Different action should fail
    assert email_service.verify_action_token(token, "reject_video", "ASTRA-2026-001") is False
    # Different entity should fail
    assert email_service.verify_action_token(token, "approve_video", "ASTRA-2026-002") is False


@pytest.mark.asyncio
async def test_send_daily_topics_email_dispatch():
    sample_topics = [
        {
            "id": "TOPIC-01",
            "title_telugu": "క్వాంటమ్ అల్గారిథమ్స్",
            "title_english": "Quantum QAOA",
            "story_type": "Free Tools",
            "hook": "Test hook",
            "giveaway_resource": "https://notion.so/test",
            "score": {"total_score": 95.0}
        }
    ]
    res = await email_service.send_daily_topics_email(sample_topics)
    assert res["sent"] is True
    assert res["recipient"] == settings.NOTIFICATION_EMAIL
    assert settings.NOTIFICATION_EMAIL == "sdodda073@gmail.com"


@pytest.mark.asyncio
async def test_send_final_video_approval_email():
    res = await email_service.send_final_video_approval_email(
        project_code="ASTRA-2026-001",
        title_telugu="క్వాంటమ్ టెస్ట్",
        title_english="Quantum QAOA Guide",
        duration_sec=15.0,
        file_hash="abcdef1234567890abcdef1234567890",
        qc_status="PASS",
        preview_url="/storage/renders/test.mp4"
    )
    assert res["sent"] is True
    assert res["recipient"] == "sdodda073@gmail.com"
