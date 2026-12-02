"""Legacy orchestrator honesty test.

Pre-M1 this test 'proved' a full run to ARCHIVED, but the render was never
written, QC was hardcoded PASS and the upload result was ignored. It now
asserts that the legacy (sample-data) pipeline STOPS at QC and that final
approval and upload are refused for simulated output.
"""

import pytest

from backend.app.core.state_machine import PipelineState
from backend.app.services.orchestrator import StudioOrchestrator


@pytest.mark.asyncio
async def test_legacy_pipeline_stops_at_qc_for_simulated_render():
    orch = StudioOrchestrator()
    scout = await orch.run_stage_0_scout()
    assert len(scout["topics"]) == 3
    assert all(t["is_mock"] for t in scout["topics"])
    assert scout["email_notification"]["sent"] is False          # SMTP not configured -> not sent

    pick = await orch.gate_1_select_topic(scout["topics"][0]["id"], actor="creator")
    await orch.gate_2_approve_script(pick["script"]["id"], actor="creator")
    res = await orch.gate_calibration_review(decision="PASS", lip_sync_rating="human: lips match",
                                             framing_ok=True, energy_ok=True)

    assert res["render"]["is_mock"] is True
    assert res["render"]["file_hash"] is None
    assert res["render"]["qc_status"] == "BLOCKED"
    assert orch.state_machine.current_state == PipelineState.QC_BLOCKED

    with pytest.raises(ValueError, match="refused"):
        await orch.gate_3_final_approval(decision="APPROVED", actor="creator")
    with pytest.raises(ValueError, match="refused"):
        await orch.delivery_service_upload(pick["project_code"], "title")
