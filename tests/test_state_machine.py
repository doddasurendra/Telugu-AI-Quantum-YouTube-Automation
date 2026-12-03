"""State machine + gates. Every human gate and stop rule has a test here."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.db.models import CostEntry, Decision, Project, StateTransition, Upload
from app.pipeline import versions as V
from app.pipeline.decisions import DecisionRefused, record_decision
from app.pipeline.state_machine import TransitionRefused
from app.pipeline.states import RESTART_TARGETS, TRANSITIONS, State
from app.services.settings_store import update_studio_settings
from tests.helpers import HAPPY_PATH

S = State


def refused(fn, *args, match: str | None = None, **kw):
    with pytest.raises(TransitionRefused) as ei:
        fn(*args, **kw)
    if match:
        assert match.lower() in str(ei.value).lower(), str(ei.value)
    return ei.value


# --- structure ----------------------------------------------------------------------


def test_all_21_steps_exist():
    assert len(State) == 23  # 21 steps, step 15 has three outcomes
    assert set(TRANSITIONS) == set(State)


def test_full_happy_path_reaches_completed_and_records_every_move(flow, session):
    flow.run_to(S.COMPLETED)
    assert flow.p.state == "COMPLETED"
    rows = list(session.execute(select(StateTransition).where(StateTransition.project_id == flow.p.id).order_by(StateTransition.id)).scalars())
    assert [r.to_state for r in rows] == ["DAILY_RESEARCH_STARTED"] + [s.value for s in HAPPY_PATH]
    for r in rows:
        assert r.actor and r.reason and r.created_at
    # the human gates recorded the exact version they passed for
    by_state = {r.to_state: r for r in rows}
    assert by_state["TOPIC_SELECTED"].version.startswith("card:")
    assert by_state["SCRIPT_APPROVED"].version.startswith("script:v1:")
    assert by_state["HUMAN_APPROVED"].version.startswith("round:1|video_long:")


def test_disallowed_jump_is_refused(flow):
    refused(flow.sm.transition, flow.p, S.READY_FOR_YOUTUBE_UPLOAD, "test", "skip ahead", match="not an allowed move")
    refused(flow.sm.transition, flow.p, S.FAILED, "test", "x")  # FAILED only through fail()


def test_reason_is_required(flow):
    flow.add_cards()
    refused(flow.sm.transition, flow.p, S.THREE_TOPICS_READY, "test", "  ", match="reason")


def test_idempotency_key_prevents_duplicate_projects(sm, session):
    a = sm.create_project("daily:2026-12-03", "Daily", "orchestrator")
    b = sm.create_project("daily:2026-12-03", "Daily again", "orchestrator")
    assert a.id == b.id
    assert session.query(Project).filter_by(idempotency_key="daily:2026-12-03").count() == 1


# --- Gate 1: topic ------------------------------------------------------------------------


def test_three_cards_with_real_urls_required(new_flow):
    f = new_flow()
    f.add_cards(n=2)
    refused(f.step, S.THREE_TOPICS_READY, prep=False, match="exactly 3")
    g = new_flow()
    g.add_cards(urls=["not a url"])
    refused(g.step, S.THREE_TOPICS_READY, prep=False, match="no real source url")
    h = new_flow()
    h.add_cards(story_type="Clickbait")
    refused(h.step, S.THREE_TOPICS_READY, prep=False, match="story type")


def test_gate1_never_passes_without_a_selection(flow):
    flow.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    refused(flow.step, S.TOPIC_SELECTED, prep=False, match="no topic has been selected")


def test_topic_selection_for_foreign_card_refused(new_flow):
    a, b = new_flow(), new_flow()
    a.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    b.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    foreign = V.project_cards(b.s, b.p.id)[0]
    with pytest.raises(DecisionRefused, match="does not belong"):
        record_decision(a.sm, a.p, gate="TOPIC", decision="SELECTED", bound_version=V.topic_version(foreign.id), actor="owner", via="dashboard")


def test_two_different_topic_selections_conflict_and_pause(flow):
    flow.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    flow.select(0)
    out = flow.select(1)
    assert out.conflict and flow.p.paused
    refused(flow.step, S.TOPIC_SELECTED, prep=False, match="paused")
    flow.sm.resume(flow.p, "owner", "will pick again")
    refused(flow.step, S.TOPIC_SELECTED, prep=False, match="no active owner selection")  # conflicted ones never count


# --- auto-select (topic only) ----------------------------------------------------------


def test_auto_select_is_off_by_default(flow):
    flow.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    with pytest.raises(DecisionRefused, match="turned off"):
        flow.select(via="auto_select")


def test_auto_select_waits_for_deadline_then_works(flow, session):
    update_studio_settings(session, {"auto_select_topic_enabled": True, "auto_select_deadline_hours": 2}, "owner")
    flow.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    with pytest.raises(DecisionRefused, match="deadline"):
        flow.select(via="auto_select")
    row = session.execute(
        select(StateTransition).where(StateTransition.project_id == flow.p.id, StateTransition.to_state == "WAITING_FOR_TOPIC_SELECTION")
    ).scalar_one()
    row.created_at = row.created_at - timedelta(hours=3)
    session.flush()
    assert not flow.select(via="auto_select").conflict
    flow.step(S.TOPIC_SELECTED, prep=False)


def test_auto_select_never_works_for_script_or_final(flow, session):
    update_studio_settings(session, {"auto_select_topic_enabled": True}, "owner")
    flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    key = V.script_version_key(V.latest_script(session, flow.p.id))
    with pytest.raises(DecisionRefused, match="only for the topic step"):
        record_decision(flow.sm, flow.p, gate="SCRIPT", decision="APPROVED", bound_version=key, actor="auto", via="auto_select")


# --- research & fact-check ------------------------------------------------------------------


def test_claim_from_unread_source_blocks_fact_check(flow):
    flow.run_to(S.RESEARCH_IN_PROGRESS)
    flow.research(fetched=False)
    refused(flow.step, S.FACT_CHECK_IN_PROGRESS, prep=False, match="actually fetched")


@pytest.mark.parametrize("verdict", ["UNVERIFIED", "FALSE"])
def test_unverified_or_false_claims_block_script(flow, verdict):
    flow.run_to(S.FACT_CHECK_IN_PROGRESS)
    flow.fact_check(verdict)
    flow.add_script()
    refused(flow.step, S.SCRIPT_DRAFT_READY, prep=False, match="must be removed")


def test_unchecked_claims_block_script(flow):
    flow.run_to(S.FACT_CHECK_IN_PROGRESS)
    flow.add_script()
    refused(flow.step, S.SCRIPT_DRAFT_READY, prep=False, match="not been fact-checked")


def test_partially_supported_needs_reviewer_note(flow):
    flow.run_to(S.FACT_CHECK_IN_PROGRESS)
    flow.fact_check("PARTIALLY_SUPPORTED")
    flow.add_script()
    refused(flow.step, S.SCRIPT_DRAFT_READY, prep=False, match="reviewer note")
    flow.fact_check("PARTIALLY_SUPPORTED", note="Only the 2025 figure is supported; script says 'about'.")
    flow.step(S.SCRIPT_DRAFT_READY, prep=False)


# --- Gate 2: script ----------------------------------------------------------------------------


def test_gate2_needs_owner_approval(flow):
    flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    refused(flow.step, S.SCRIPT_APPROVED, prep=False, match="no owner approval")


def test_script_approval_is_bound_to_content_hash(flow, session):
    flow.run_to(S.SCRIPT_APPROVED)
    flow.add_script("edited after approval")  # an edit creates a new version
    refused(flow.step, S.VOICE_IN_PROGRESS, prep=False, match="no owner approval")


def test_approval_for_old_script_version_refused(flow, session):
    flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    old_key = V.script_version_key(V.latest_script(session, flow.p.id))
    flow.add_script("v2")
    with pytest.raises(DecisionRefused, match="older version"):
        record_decision(flow.sm, flow.p, gate="SCRIPT", decision="APPROVED", bound_version=old_key, actor="owner", via="dashboard")


def test_changes_requested_needs_a_new_script_version(flow):
    flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    flow.decide_script("CHANGES_REQUESTED")
    flow.step(S.SCRIPT_DRAFT_READY, prep=False)
    refused(flow.step, S.WAITING_FOR_SCRIPT_APPROVAL, prep=False, match="new version is needed")
    flow.add_script("fixed the marked parts")
    flow.step(S.WAITING_FOR_SCRIPT_APPROVAL, prep=False)
    flow.decide_script("APPROVED")
    flow.step(S.SCRIPT_APPROVED, prep=False)


def test_approve_and_changes_for_same_script_version_conflict(flow):
    flow.run_to(S.WAITING_FOR_SCRIPT_APPROVAL)
    flow.decide_script("APPROVED")
    assert flow.decide_script("CHANGES_REQUESTED").conflict
    assert flow.p.paused


# --- production, QC --------------------------------------------------------------------------


def test_no_video_files_no_qc(flow):
    flow.run_to(S.VIDEO_PRODUCTION_IN_PROGRESS)
    refused(flow.step, S.VIDEO_QC_IN_PROGRESS, prep=False, match="no rendered video_long")


def test_missing_file_on_disk_is_not_a_render(flow):
    flow.run_to(S.VIDEO_PRODUCTION_IN_PROGRESS)
    flow.add_videos()
    from pathlib import Path

    Path(V.current_artifact(flow.s, flow.p.id, "video_long").path).unlink()
    refused(flow.step, S.VIDEO_QC_IN_PROGRESS, prep=False, match="missing on disk")


def test_qc_blocked_stops_pipeline(flow):
    flow.run_to(S.VIDEO_QC_IN_PROGRESS)
    flow.add_qc("BLOCKED")
    refused(flow.step, S.VIDEO_READY_FOR_HUMAN_REVIEW, prep=False, match="QC for video_long is BLOCKED")


def test_changed_file_needs_new_qc_report(flow):
    flow.run_to(S.VIDEO_QC_IN_PROGRESS)
    flow.add_qc("PASS")
    flow.add_file("video_long", b"re-rendered")
    refused(flow.step, S.VIDEO_READY_FOR_HUMAN_REVIEW, prep=False, match="no QC report for the current video_long")


# --- Gate 3: final ----------------------------------------------------------------------------


def _to_waiting_final(flow):
    flow.run_to(S.WAITING_FOR_EMAIL_APPROVAL)


def test_review_email_must_be_sent_before_waiting(flow):
    flow.run_to(S.VIDEO_READY_FOR_HUMAN_REVIEW)
    flow.add_file("thumbnail")
    flow.add_meta()
    refused(flow.step, S.WAITING_FOR_EMAIL_APPROVAL, prep=False, match="not been SENT")
    flow.send_review(status="FAILED")
    refused(flow.step, S.WAITING_FOR_EMAIL_APPROVAL, prep=False, match="not been SENT")
    flow.send_review(status="SENT")
    flow.step(S.WAITING_FOR_EMAIL_APPROVAL, prep=False)


def test_silence_is_never_approval(flow):
    _to_waiting_final(flow)
    for target in (S.HUMAN_APPROVED, S.CHANGES_REQUESTED, S.REJECTED):
        refused(flow.step, target, prep=False, match="no active owner decision")


def test_no_upload_without_approval_even_if_state_is_tampered(flow, session):
    _to_waiting_final(flow)
    flow.p.state = S.HUMAN_APPROVED.value  # simulate a bug/tamper that skipped Gate 3
    refused(flow.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="no active owner decision APPROVED")


@pytest.mark.parametrize("change", ["video_long", "video_short", "thumbnail", "metadata"])
def test_any_change_after_approval_cancels_it(flow, change):
    _to_waiting_final(flow)
    flow.decide_final("APPROVED")
    flow.step(S.HUMAN_APPROVED, prep=False)
    if change == "metadata":
        flow.add_meta()
    else:
        flow.add_file(change, b"changed after approval")
    refused(flow.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="no active owner decision APPROVED")


def test_file_edited_on_disk_after_approval_is_caught(flow):
    _to_waiting_final(flow)
    flow.decide_final("APPROVED")
    flow.step(S.HUMAN_APPROVED, prep=False)
    from pathlib import Path

    Path(V.current_artifact(flow.s, flow.p.id, "video_long").path).write_bytes(b"swapped file, same DB row")
    refused(flow.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="changed on disk")


def test_late_reject_after_approval_pauses_and_blocks_upload(flow):
    _to_waiting_final(flow)
    flow.decide_final("APPROVED")
    flow.step(S.HUMAN_APPROVED, prep=False)
    assert flow.decide_final("REJECTED").conflict
    refused(flow.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="paused")
    flow.sm.resume(flow.p, "owner", "looked at it")
    refused(flow.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="no active owner decision")


def test_changes_requested_goes_back_through_qc_and_new_review_round(flow, session):
    _to_waiting_final(flow)
    old_key = flow.bundle_key()
    flow.decide_final("CHANGES_REQUESTED")
    flow.step(S.CHANGES_REQUESTED, prep=False)
    flow.step(S.VIDEO_READY_FOR_HUMAN_REVIEW, prep=False)  # metadata-only fix: QC still valid
    assert flow.p.review_round == 2
    assert flow.bundle_key() != old_key
    refused(flow.step, S.WAITING_FOR_EMAIL_APPROVAL, prep=False, match="not been SENT")  # old email does not count
    flow.send_review()
    flow.step(S.WAITING_FOR_EMAIL_APPROVAL, prep=False)
    with pytest.raises(DecisionRefused, match="older version"):  # a link from round 1 cannot approve round 2
        record_decision(flow.sm, flow.p, gate="FINAL", decision="APPROVED", bound_version=old_key, actor="owner", via="email_link")


def test_rejected_is_terminal(flow):
    _to_waiting_final(flow)
    flow.decide_final("REJECTED")
    flow.step(S.REJECTED, prep=False)
    refused(flow.sm.fail, flow.p, "test", "x", match="cannot fail")
    assert TRANSITIONS[S.REJECTED] == set()


# --- upload ----------------------------------------------------------------------------------------


def test_same_approved_video_is_never_uploaded_twice(flow, session):
    flow.run_to(S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED)
    flow.p.state = S.READY_FOR_YOUTUBE_UPLOAD.value  # pretend a retry loop came back here
    refused(flow.step, S.YOUTUBE_UPLOAD_IN_PROGRESS, prep=False, match="already uploaded")
    with pytest.raises(Exception):  # the database also refuses a second record for the bundle
        flow.upload(video_id="other")


def test_same_files_never_reuploaded_after_restart_and_new_approval(flow):
    """Regression: dedupe must be by file hash, not by review bundle/round."""
    flow.run_to(S.ARCHIVING_IN_PROGRESS)
    flow.sm.fail(flow.p, "archivist", "Drive API 503")
    flow.sm.restart(flow.p, S.VIDEO_PRODUCTION_IN_PROGRESS, "owner", "start over")
    flow.step(S.VIDEO_QC_IN_PROGRESS, prep=False)  # same files, still valid
    flow.step(S.VIDEO_READY_FOR_HUMAN_REVIEW, prep=False)  # round 2
    flow.send_review()
    flow.step(S.WAITING_FOR_EMAIL_APPROVAL, prep=False)
    flow.decide_final("APPROVED")
    flow.step(S.HUMAN_APPROVED, prep=False)
    refused(flow.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="already uploaded")
    # ...and the project is not stuck: archiving the real upload still works.
    flow.sm.fail(flow.p, "owner", "already on YouTube; archive only")
    flow.sm.restart(flow.p, S.ARCHIVING_IN_PROGRESS, "owner", "archive the earlier upload")
    flow.step(S.COMPLETED)
    assert flow.p.state == "COMPLETED"


def test_upload_needs_both_formats(flow, session):
    flow.run_to(S.YOUTUBE_UPLOAD_IN_PROGRESS)
    rows = flow.upload()
    session.delete(rows[1])
    session.flush()
    refused(flow.step, S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED, prep=False, match="no upload record for the approved video_short")


def test_upload_needs_a_real_video_id(flow):
    flow.run_to(S.YOUTUBE_UPLOAD_IN_PROGRESS)
    flow.upload(video_id="")
    refused(flow.step, S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED, prep=False, match="real video ID")


def test_wrong_channel_is_refused(flow):
    flow.run_to(S.YOUTUBE_UPLOAD_IN_PROGRESS)
    flow.upload(handle="@SomeOtherChannel")
    refused(flow.step, S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED, prep=False, match="not the verified channel")


def test_public_upload_refused_while_public_publishing_off(flow):
    flow.run_to(S.YOUTUBE_UPLOAD_IN_PROGRESS)
    flow.upload(privacy="public")
    refused(flow.step, S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED, prep=False, match="public publishing is OFF")


def test_completed_needs_real_drive_folder(flow):
    flow.run_to(S.ARCHIVING_IN_PROGRESS)
    flow.archive(url="file:///C:/local/folder")
    refused(flow.step, S.COMPLETED, prep=False, match="Google Drive")


# --- FAILED and restart ---------------------------------------------------------------------------


def test_fail_from_any_step_needs_reason(flow):
    flow.run_to(S.VOICE_IN_PROGRESS)
    refused(flow.sm.fail, flow.p, "test", " ", match="reason")
    flow.sm.fail(flow.p, "video agent", "TTS provider returned 500")
    assert flow.p.state == "FAILED" and flow.p.failed_from_state == "VOICE_IN_PROGRESS"


@pytest.mark.parametrize("target", [S.HUMAN_APPROVED, S.READY_FOR_YOUTUBE_UPLOAD, S.YOUTUBE_UPLOAD_IN_PROGRESS,
                                    S.YOUTUBE_UPLOADED_PRIVATE_OR_SCHEDULED, S.COMPLETED, S.WAITING_FOR_EMAIL_APPROVAL])
def test_restart_can_never_jump_to_upload_or_past_gate3(flow, target):
    flow.run_to(S.HUMAN_APPROVED)
    flow.sm.fail(flow.p, "test", "network error")
    refused(flow.sm.restart, flow.p, target, "test", "retry", match="restart from FAILED may only go to")


def test_restart_cancels_final_approval_and_needs_fresh_review(flow, session):
    flow.run_to(S.HUMAN_APPROVED)
    flow.sm.fail(flow.p, "publisher", "quota exceeded")
    flow.sm.restart(flow.p, S.VIDEO_PRODUCTION_IN_PROGRESS, "owner", "retry")
    statuses = {d.status for d in session.execute(select(Decision).where(Decision.gate == "FINAL", Decision.project_id == flow.p.id)).scalars()}
    assert statuses == {"CANCELLED"}
    flow.step(S.VIDEO_QC_IN_PROGRESS, prep=False)  # same files, still valid
    flow.step(S.VIDEO_READY_FOR_HUMAN_REVIEW, prep=False)
    refused(flow.step, S.WAITING_FOR_EMAIL_APPROVAL, prep=False, match="not been SENT")
    flow.send_review()
    flow.step(S.WAITING_FOR_EMAIL_APPROVAL, prep=False)
    refused(flow.step, S.HUMAN_APPROVED, prep=False, match="no active owner decision")


def test_restart_to_script_draft_cancels_script_approval(flow, session):
    flow.run_to(S.VOICE_IN_PROGRESS)
    flow.sm.fail(flow.p, "test", "x")
    flow.sm.restart(flow.p, S.SCRIPT_DRAFT_READY, "owner", "rewrite")
    flow.step(S.WAITING_FOR_SCRIPT_APPROVAL, prep=False)
    refused(flow.step, S.SCRIPT_APPROVED, prep=False, match="no owner approval")


def test_restart_to_voice_still_requires_valid_script_approval(flow):
    flow.run_to(S.VOICE_IN_PROGRESS)
    flow.sm.fail(flow.p, "test", "x")
    flow.add_script("someone edited it while failed")
    refused(flow.sm.restart, flow.p, S.VOICE_IN_PROGRESS, "owner", "retry", match="no owner approval")


def test_regression_failed_to_archiving_bypass_is_closed(flow):
    """Old build: FAILED -> ARCHIVING -> COMPLETED without any upload."""
    flow.run_to(S.SCRIPT_APPROVED)
    flow.sm.fail(flow.p, "test", "x")
    refused(flow.sm.restart, flow.p, S.ARCHIVING_IN_PROGRESS, "owner", "archive", match="no real, owner-approved YouTube upload")


def test_restart_to_archiving_allowed_after_real_upload(flow):
    flow.run_to(S.ARCHIVING_IN_PROGRESS)
    flow.sm.fail(flow.p, "archivist", "Drive API 503")
    flow.sm.restart(flow.p, S.ARCHIVING_IN_PROGRESS, "owner", "Drive is back")
    flow.step(S.COMPLETED)
    assert flow.p.state == "COMPLETED"


def test_restart_targets_are_all_before_gate3_except_archiving():
    from app.pipeline.states import position

    for t in RESTART_TARGETS:
        assert t is S.ARCHIVING_IN_PROGRESS or position(t) < position(S.WAITING_FOR_EMAIL_APPROVAL)


# --- [SAMPLE] data ------------------------------------------------------------------------------


def test_sample_projects_are_labelled_and_never_selectable(new_flow):
    f = new_flow(is_sample=True)
    assert f.p.title.startswith("[SAMPLE] ")
    f.run_to(S.WAITING_FOR_TOPIC_SELECTION)
    with pytest.raises(DecisionRefused, match="SAMPLE"):
        f.select()


def test_real_project_cannot_pretend_to_be_sample_label(sm):
    with pytest.raises(ValueError):
        sm.create_project("x", "[SAMPLE] sneaky", "test", is_sample=False)


def test_sample_project_forced_forward_still_cannot_be_approved_or_uploaded(new_flow):
    f = new_flow(is_sample=True)
    f.p.is_sample = False
    f.run_to(S.WAITING_FOR_EMAIL_APPROVAL)
    f.p.is_sample = True  # e.g. sample data that slipped into the pipeline
    with pytest.raises(DecisionRefused, match="SAMPLE"):
        f.decide_final()
    f.p.state = S.HUMAN_APPROVED.value
    refused(f.step, S.READY_FOR_YOUTUBE_UPLOAD, prep=False, match="SAMPLE")


def test_sample_media_in_real_project_cannot_be_approved(flow):
    flow.run_to(S.VIDEO_READY_FOR_HUMAN_REVIEW)
    flow.add_file("thumbnail", is_sample=True)
    flow.add_meta()
    flow.send_review()
    flow.step(S.WAITING_FOR_EMAIL_APPROVAL, prep=False)
    with pytest.raises(DecisionRefused, match="SAMPLE"):
        flow.decide_final()


def test_sample_script_cannot_be_approved(flow):
    flow.run_to(S.FACT_CHECK_IN_PROGRESS)
    flow.fact_check()
    flow.add_script(is_sample=True)
    flow.step(S.SCRIPT_DRAFT_READY, prep=False)
    flow.step(S.WAITING_FOR_SCRIPT_APPROVAL, prep=False)
    with pytest.raises(DecisionRefused, match="SAMPLE"):
        flow.decide_script()


# --- kill switch and budgets ----------------------------------------------------------------------


def test_kill_switch_stops_moves_but_fail_still_works(flow, session):
    flow.add_cards()
    update_studio_settings(session, {"kill_switch": True}, "owner")
    refused(flow.step, S.THREE_TOPICS_READY, prep=False, match="kill switch")
    flow.sm.fail(flow.p, "owner", "stopped by kill switch")
    refused(flow.sm.restart, flow.p, S.DAILY_RESEARCH_STARTED, "owner", "retry", match="kill switch")


@pytest.mark.parametrize("kind,match", [("daily", "Daily budget"), ("per_video", "Per-video budget")])
def test_budgets_stop_moves(flow, session, kind, match):
    update_studio_settings(session, {"max_cost_per_video_usd": 2, "daily_budget_usd": 5, "monthly_budget_usd": 50}, "owner")
    flow.add_cards()
    pid = flow.p.id if kind == "per_video" else None
    session.add(CostEntry(project_id=pid, amount_usd=2.0 if pid else 5.0, description="test"))
    session.flush()
    refused(flow.step, S.THREE_TOPICS_READY, prep=False, match=match)


def test_monthly_budget_counts_the_whole_month_in_kolkata_time(session):
    from datetime import datetime

    from app.services.budget import check_stop
    from app.services.settings_store import get_studio_settings

    update_studio_settings(session, {"daily_budget_usd": 5, "monthly_budget_usd": 20}, "owner")
    # 3 Dec 2026 10:00 UTC = 15:30 IST. Spend 20 on 1 Dec IST, nothing today.
    session.add(CostEntry(amount_usd=20.0, description="earlier", created_at=datetime(2026, 12, 1, 6, 0)))
    # Spent on 30 Nov IST (previous month) must not count.
    session.add(CostEntry(amount_usd=99.0, description="last month", created_at=datetime(2026, 11, 30, 10, 0)))
    session.flush()
    res = check_stop(session, get_studio_settings(session), now_utc=datetime(2026, 12, 3, 10, 0))
    assert res.stopped and any("Monthly budget" in r for r in res.reasons)
    assert not any("Daily budget" in r for r in res.reasons)
