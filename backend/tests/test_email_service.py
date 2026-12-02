"""Email service: signed tokens, and no fake 'sent' when SMTP is not configured."""

import pytest

from backend.app.services.email_service import email_service


def test_action_token_generation_and_verification():
    token = email_service.generate_action_token("approve_video", "ASTRA-2026-001", version="sha1")
    assert token and "." in token
    assert email_service.verify_action_token(token, "approve_video", "ASTRA-2026-001", version="sha1") is True
    assert email_service.verify_action_token(token, "reject_video", "ASTRA-2026-001") is False
    assert email_service.verify_action_token(token, "approve_video", "ASTRA-2026-002") is False
    assert email_service.verify_action_token(token, "approve_video", "ASTRA-2026-001", version="sha2") is False


@pytest.mark.asyncio
async def test_daily_topics_email_not_sent_when_unconfigured():
    res = await email_service.send_daily_topics_email([{
        "id": "TOPIC-01", "title_telugu": "క్వాంటమ్", "title_english": "Quantum", "story_type": "Free Tools",
        "hook": "h", "giveaway_resource": "https://example.invalid", "score": {"total_score": 50.0}}])
    assert res["sent"] is False
    assert res["mode"] == "NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_final_video_email_not_sent_when_unconfigured():
    res = await email_service.send_final_video_approval_email(
        project_code="ASTRA-2026-001", title_telugu="t", title_english="t", duration_sec=15.0,
        file_hash=None, qc_status="BLOCKED", preview_url="")
    assert res["sent"] is False
