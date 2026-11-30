"""Complete End-to-End Pipeline Integration Test

Tests Stage 0 (Scout) -> Gate 1 (Topic Selection) -> Stage 1 (Deep Research)
-> Stage 2 (Script Lock) -> Gate (Face+Voice Calibration) -> Stage 3 (Factory Render & QC)
-> Gate 3 (Final Approval) -> Stage 4 (Delivery Packaging & YouTube Private Upload to @SurendraDodda-r9y)
-> Google Drive Folder Archival
"""

import pytest
from backend.app.services.orchestrator import StudioOrchestrator
from backend.app.core.state_machine import PipelineState
from backend.app.core.config import settings


@pytest.mark.asyncio
async def test_full_automation_e2e_pipeline():
    orch = StudioOrchestrator()
    assert orch.state_machine.current_state == PipelineState.PENDING_RESEARCH

    # Step 1: Stage 0 Morning Scout & Email Dispatch
    scout_res = await orch.run_stage_0_scout()
    assert orch.state_machine.current_state == PipelineState.TOPICS_READY
    assert len(scout_res["topics"]) == 3
    assert scout_res["email_notification"]["recipient"] == "sdodda073@gmail.com"

    # Step 2: Human Gate 1 Topic Selection
    chosen_topic_id = scout_res["topics"][0]["id"]
    pick_res = await orch.gate_1_select_topic(chosen_topic_id, actor="creator")
    assert orch.state_machine.current_state == PipelineState.SCRIPT_REVIEW
    assert "project_code" in pick_res
    assert pick_res["script"]["is_locked"] is False

    # Step 3: Human Gate 2 Script Approval & Lock
    script_id = pick_res["script"]["id"]
    lock_res = await orch.gate_2_approve_script(script_id, actor="creator")
    assert orch.state_machine.current_state == PipelineState.AVATAR_REVIEW

    # Step 4: Face & Voice 1-Time Calibration Review
    calib_res = await orch.gate_calibration_review(
        decision="PASS",
        lip_sync_rating=97.0,
        framing_ok=True,
        energy_ok=True,
        notes="All 3 calibration criteria passed."
    )
    # Passed calibration triggers Factory rendering and moves to FINAL_REVIEW
    assert orch.state_machine.current_state == PipelineState.FINAL_REVIEW
    assert calib_res["render"] is not None
    assert len(calib_res["render"]["file_hash"]) == 64

    # Step 5: Human Gate 3 Final Video Approval
    final_res = await orch.gate_3_final_approval(decision="APPROVED", actor="creator")
    assert orch.state_machine.current_state == PipelineState.APPROVED_TO_PUBLISH
    assert final_res["ready_for_upload"] is True

    # Step 6: Delivery Package verification
    pkg = final_res["delivery_package"]
    assert "TIMESTAMPS" in pkg["description"]
    assert "FREE" in pkg["pinned_comment"]
    assert len(pkg["free_resource_url"]) > 0

    # Step 7: YouTube Upload to @SurendraDodda-r9y and Google Drive Archiving
    upload_res = await orch.delivery_service_upload(
        project_code=pick_res["project_code"],
        title="Quantum Algorithms in Telugu"
    )
    assert orch.state_machine.current_state == PipelineState.ARCHIVED
    assert upload_res["channel"] == "@SurendraDodda-r9y"
    assert upload_res["youtube"]["channel_handle"] == "@SurendraDodda-r9y"
    assert upload_res["drive"]["root_folder"] == "YouTube_Telugu_Automation_SurendraDodda"
    assert len(upload_res["drive"]["archived_files"]) >= 4
