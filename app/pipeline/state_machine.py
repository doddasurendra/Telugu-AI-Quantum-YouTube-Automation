"""The only code allowed to change a project's state.

Every move: is it an allowed edge? is the project paused? is the kill switch on
or a budget reached? does the gate for the target state pass (checked in the
DB)? Then the move is written to state_transitions with time, actor, reason and
the exact version the gate passed for.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import Decision, Notification, Project, StateTransition
from app.pipeline.gates import GATES, GateContext, GateResult
from app.pipeline.states import RESTART_TARGETS, TERMINAL, TRANSITIONS, State, position
from app.services.audit import audit
from app.services.budget import check_stop
from app.services.settings_store import get_studio_settings
from app.settings import EnvSettings

S = State
SAMPLE_PREFIX = "[SAMPLE] "


class TransitionRefused(Exception):
    def __init__(self, reasons: list[str]):
        self.reasons = reasons
        super().__init__("; ".join(reasons))


@dataclass
class StateMachine:
    session: Session
    env: EnvSettings

    # --- project creation ----------------------------------------------------
    def create_project(self, idempotency_key: str, title: str, actor: str, is_sample: bool = False) -> Project:
        """Idempotent: the same key always returns the same project (no duplicates on restart)."""
        existing = self.session.execute(
            select(Project).where(Project.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        if is_sample and not title.startswith(SAMPLE_PREFIX):
            title = SAMPLE_PREFIX + title
        if not is_sample and title.startswith("[SAMPLE]"):
            raise ValueError("only sample projects may carry the [SAMPLE] label")
        project = Project(idempotency_key=idempotency_key, title=title, state=S.DAILY_RESEARCH_STARTED.value, is_sample=is_sample)
        self.session.add(project)
        self.session.flush()
        self.session.add(
            StateTransition(project_id=project.id, from_state=None, to_state=project.state, actor=actor, reason="project created")
        )
        audit(self.session, actor, "project.created", project.id, idempotency_key=idempotency_key, is_sample=is_sample)
        return project

    # --- checks ------------------------------------------------------------------
    def _ctx(self, project: Project) -> GateContext:
        return GateContext(self.session, project, get_studio_settings(self.session), self.env)

    def check(self, project: Project, target: State) -> GateResult:
        """Would a move to ``target`` be allowed right now? (No side effects.)"""
        current = State(project.state)
        reasons: list[str] = []
        if target is S.FAILED:
            return GateResult.fail("use fail() to move a project to FAILED")
        if current is S.FAILED:
            if target not in RESTART_TARGETS:
                reasons.append(f"a restart from FAILED may only go to {[s.value for s in RESTART_TARGETS]}")
        elif target not in TRANSITIONS[current]:
            reasons.append(f"{current.value} -> {target.value} is not an allowed move")
        if project.paused:
            reasons.append(f"project is paused for the owner: {project.pause_reason}")
        stop = check_stop(self.session, get_studio_settings(self.session), project_id=project.id)
        reasons.extend(stop.reasons)
        if reasons:
            return GateResult(False, reasons)
        return GATES[target](self._ctx(project))

    # --- moves ---------------------------------------------------------------------
    def transition(self, project: Project, target: State, actor: str, reason: str) -> StateTransition:
        if State(project.state) is S.FAILED:
            raise TransitionRefused(["project is FAILED; use restart()"])
        return self._move(project, target, actor, reason)

    def _move(self, project: Project, target: State, actor: str, reason: str) -> StateTransition:
        if not reason.strip():
            raise TransitionRefused(["a reason is required"])
        result = self.check(project, target)
        if not result.ok:
            audit(self.session, actor, "transition.refused", project.id, frm=project.state, to=target.value, reasons=result.reasons)
            raise TransitionRefused(result.reasons)
        frm = project.state
        project.state = target.value
        if target is S.VIDEO_READY_FOR_HUMAN_REVIEW:
            # A new review round: links and approvals from earlier rounds stop matching.
            project.review_round += 1
            self._supersede(project, gates=("FINAL",), why="new review round")
        tr = StateTransition(project_id=project.id, from_state=frm, to_state=target.value, actor=actor, reason=reason, version=result.version)
        self.session.add(tr)
        audit(self.session, actor, "transition", project.id, frm=frm, to=target.value, version=result.version)
        self.session.flush()
        return tr

    def fail(self, project: Project, actor: str, reason: str) -> StateTransition:
        """FAILED is reachable from any non-terminal state; a reason is mandatory.
        Allowed even when the kill switch is on or a budget is reached."""
        current = State(project.state)
        if current in TERMINAL or current is S.FAILED:
            raise TransitionRefused([f"cannot fail a project that is {current.value}"])
        if not reason.strip():
            raise TransitionRefused(["a failure reason is required"])
        project.failed_from_state = current.value
        project.failure_reason = reason
        project.state = S.FAILED.value
        tr = StateTransition(project_id=project.id, from_state=current.value, to_state=S.FAILED.value, actor=actor, reason=reason)
        self.session.add(tr)
        audit(self.session, actor, "project.failed", project.id, frm=current.value, reason=reason)
        self.session.flush()
        return tr

    def restart(self, project: Project, target: State, actor: str, reason: str) -> StateTransition:
        """Restart from FAILED. Earlier approvals that come after ``target`` are
        cancelled, so the project goes back through every later gate."""
        if State(project.state) is not S.FAILED:
            raise TransitionRefused(["only FAILED projects can be restarted"])
        if target is not S.ARCHIVING_IN_PROGRESS:
            gates = ["FINAL"]
            if position(target) <= position(S.WAITING_FOR_SCRIPT_APPROVAL):
                gates.append("SCRIPT")
            if position(target) <= position(S.WAITING_FOR_TOPIC_SELECTION):
                gates.append("TOPIC")
            # Check first (without side effects) so a refused restart cancels nothing.
            probe = self.check(project, target)
            if not probe.ok:
                raise TransitionRefused(probe.reasons)
            self._supersede(project, gates=tuple(gates), why=f"restart to {target.value}")
            if "TOPIC" in gates:
                project.selected_topic_card_id = None
        tr = self._move(project, target, actor, reason)
        project.restart_count += 1
        project.failure_reason = None
        return tr

    def _supersede(self, project: Project, gates: tuple[str, ...], why: str) -> None:
        self.session.execute(
            update(Decision)
            .where(Decision.project_id == project.id, Decision.gate.in_(gates), Decision.status == "ACTIVE")
            .values(status="CANCELLED", cancelled_reason=why)
        )
        self.session.execute(
            update(Notification)
            .where(Notification.project_id == project.id, Notification.gate.in_(gates), Notification.status == "SENT")
            .values(status="SUPERSEDED")
        )

    # --- pause / resume ------------------------------------------------------------
    def pause(self, project: Project, actor: str, reason: str) -> None:
        project.paused = True
        project.pause_reason = reason
        audit(self.session, actor, "project.paused", project.id, reason=reason)

    def resume(self, project: Project, actor: str, note: str) -> None:
        """Owner resolves a pause. Conflicting decisions stay CONFLICTED (never
        count); the owner decides again afterwards."""
        if not project.paused:
            raise TransitionRefused(["project is not paused"])
        project.paused = False
        project.pause_reason = None
        audit(self.session, actor, "project.resumed", project.id, note=note)


def get_project(session: Session, project_id: int) -> Optional[Project]:
    return session.get(Project, project_id)
