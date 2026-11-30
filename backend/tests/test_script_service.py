"""Unit tests for Stage 2: Script generation & lock"""

import pytest
from backend.app.services.script_service import ScriptService


@pytest.mark.asyncio
async def test_script_generation_and_lock():
    svc = ScriptService()
    script = await svc.generate_script(
        project_id="PROJ-TEST-001",
        topic_title_english="QAOA Quantum Optimization",
        topic_title_telugu="క్వాంటమ్ అల్గారిథమ్స్"
    )

    assert script.id.startswith("SCR-")
    assert len(script.scenes) >= 5
    assert script.audio_language == "te"
    assert script.text_language == "en"
    assert "QAOA" in script.pronunciation_dict
    assert not script.is_locked

    locked = await svc.approve_and_lock_script(script.id, actor="test_user")
    assert locked.is_locked
    assert locked.approved_by == "test_user"
