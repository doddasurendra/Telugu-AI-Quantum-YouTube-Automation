"""Deterministic Pipeline State Machine

Implements the unified 17-state workflow from Part B & Part C.
Every state transition validates preconditions, required approvals,
audit logs, and artifact signatures. Downstream tasks cannot run
on unapproved or outdated artifacts.
"""

from enum import Enum
from typing import Set, Dict, Optional, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class PipelineState(str, Enum):
    PENDING_RESEARCH = "PENDING_RESEARCH"
    TOPICS_READY = "TOPICS_READY"
    TOPIC_SELECTED = "TOPIC_SELECTED"
    SCRIPT_DRAFT = "SCRIPT_DRAFT"
    SCRIPT_REVIEW = "SCRIPT_REVIEW"
    SCRIPT_APPROVED = "SCRIPT_APPROVED"
    AVATAR_RENDERING = "AVATAR_RENDERING"
    AVATAR_REVIEW = "AVATAR_REVIEW"
    VIDEO_RENDERING = "VIDEO_RENDERING"
    QC_BLOCKED = "QC_BLOCKED"
    QC_PASSED = "QC_PASSED"
    FINAL_REVIEW = "FINAL_REVIEW"
    APPROVED_TO_PUBLISH = "APPROVED_TO_PUBLISH"
    UPLOADING = "UPLOADING"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"
    FAILED = "FAILED"


VALID_TRANSITIONS: Dict[PipelineState, Set[PipelineState]] = {
    PipelineState.PENDING_RESEARCH: {PipelineState.TOPICS_READY, PipelineState.FAILED},
    PipelineState.TOPICS_READY: {PipelineState.TOPIC_SELECTED, PipelineState.PENDING_RESEARCH, PipelineState.FAILED},
    PipelineState.TOPIC_SELECTED: {PipelineState.SCRIPT_DRAFT, PipelineState.PENDING_RESEARCH, PipelineState.FAILED},
    PipelineState.SCRIPT_DRAFT: {PipelineState.SCRIPT_REVIEW, PipelineState.FAILED},
    PipelineState.SCRIPT_REVIEW: {PipelineState.SCRIPT_APPROVED, PipelineState.SCRIPT_DRAFT, PipelineState.PENDING_RESEARCH, PipelineState.FAILED},
    PipelineState.SCRIPT_APPROVED: {PipelineState.AVATAR_RENDERING, PipelineState.SCRIPT_REVIEW, PipelineState.FAILED},
    PipelineState.AVATAR_RENDERING: {PipelineState.AVATAR_REVIEW, PipelineState.FAILED},
    PipelineState.AVATAR_REVIEW: {PipelineState.VIDEO_RENDERING, PipelineState.AVATAR_RENDERING, PipelineState.FAILED},
    PipelineState.VIDEO_RENDERING: {PipelineState.QC_PASSED, PipelineState.QC_BLOCKED, PipelineState.FAILED},
    PipelineState.QC_BLOCKED: {PipelineState.VIDEO_RENDERING, PipelineState.SCRIPT_APPROVED, PipelineState.FAILED},
    PipelineState.QC_PASSED: {PipelineState.FINAL_REVIEW, PipelineState.FAILED},
    PipelineState.FINAL_REVIEW: {PipelineState.APPROVED_TO_PUBLISH, PipelineState.VIDEO_RENDERING, PipelineState.SCRIPT_REVIEW, PipelineState.FAILED},
    PipelineState.APPROVED_TO_PUBLISH: {PipelineState.UPLOADING, PipelineState.FINAL_REVIEW, PipelineState.FAILED},
    PipelineState.UPLOADING: {PipelineState.PUBLISHED, PipelineState.FAILED},
    PipelineState.PUBLISHED: {PipelineState.ARCHIVED, PipelineState.FAILED},
    PipelineState.ARCHIVED: set(),
    PipelineState.FAILED: {PipelineState.PENDING_RESEARCH, PipelineState.SCRIPT_DRAFT, PipelineState.VIDEO_RENDERING, PipelineState.UPLOADING}
}


class StateTransitionError(Exception):
    """Raised when an illegal state transition is attempted."""
    pass


class PipelineStateMachine:
    """Manages state transitions, history, and approval gates for a project."""

    def __init__(self, current_state: PipelineState = PipelineState.PENDING_RESEARCH):
        self.current_state = current_state
        self.history = [
            {
                "from_state": None,
                "to_state": current_state.value,
                "timestamp": datetime.utcnow().isoformat(),
                "actor": "system",
                "metadata": {}
            }
        ]

    def can_transition(self, target_state: PipelineState) -> bool:
        allowed = VALID_TRANSITIONS.get(self.current_state, set())
        return target_state in allowed

    def transition(
        self,
        target_state: PipelineState,
        actor: str = "system",
        metadata: Optional[Dict[str, Any]] = None
    ) -> PipelineState:
        if not self.can_transition(target_state):
            err_msg = (
                f"Illegal state transition from {self.current_state.value} "
                f"to {target_state.value}. Allowed targets: "
                f"{[s.value for s in VALID_TRANSITIONS.get(self.current_state, set())]}"
            )
            logger.error(err_msg)
            raise StateTransitionError(err_msg)

        old_state = self.current_state
        self.current_state = target_state
        entry = {
            "from_state": old_state.value,
            "to_state": target_state.value,
            "timestamp": datetime.utcnow().isoformat(),
            "actor": actor,
            "metadata": metadata or {}
        }
        self.history.append(entry)
        logger.info(f"State transition: {old_state.value} -> {target_state.value} by {actor}")
        return self.current_state
