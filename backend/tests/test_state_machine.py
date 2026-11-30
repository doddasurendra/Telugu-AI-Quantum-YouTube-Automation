"""Unit tests for Pipeline State Machine"""

import pytest
from backend.app.core.state_machine import (
    PipelineStateMachine, PipelineState, StateTransitionError
)


def test_initial_state():
    sm = PipelineStateMachine()
    assert sm.current_state == PipelineState.PENDING_RESEARCH
    assert len(sm.history) == 1


def test_valid_transitions_sequence():
    sm = PipelineStateMachine()
    # 0 -> Topics Ready
    sm.transition(PipelineState.TOPICS_READY)
    assert sm.current_state == PipelineState.TOPICS_READY

    # Gate 1: Topic Selected
    sm.transition(PipelineState.TOPIC_SELECTED)
    assert sm.current_state == PipelineState.TOPIC_SELECTED

    # Stage 1: Script Draft
    sm.transition(PipelineState.SCRIPT_DRAFT)
    assert sm.current_state == PipelineState.SCRIPT_DRAFT

    # Gate 2: Script Review -> Approved
    sm.transition(PipelineState.SCRIPT_REVIEW)
    sm.transition(PipelineState.SCRIPT_APPROVED)
    assert sm.current_state == PipelineState.SCRIPT_APPROVED


def test_invalid_transition_raises_error():
    sm = PipelineStateMachine()
    # Cannot jump straight from PENDING_RESEARCH to PUBLISHED
    with pytest.raises(StateTransitionError):
        sm.transition(PipelineState.PUBLISHED)
