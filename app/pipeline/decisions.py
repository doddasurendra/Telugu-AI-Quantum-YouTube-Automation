"""Recording owner decisions at the three human gates.

A decision is always bound to the exact current version (topic card id, script
content hash, or video hashes + metadata version + thumbnail hash + review
round). A decision for any other version is refused. Conflicting decisions
pause the project for the owner and neither one counts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Decision, Project, StateTransition, TopicCard
from app.db.session import utcnow
from app.pipeline import versions as V
from app.pipeline.state_machine import StateMachine
from app.pipeline.states import State
from app.services.audit import audit
from app.services.settings_store import get_studio_settings

S = State

ALLOWED = {
    "TOPIC": {"SELECTED"},
    "SCRIPT": {"APPROVED", "CHANGES_REQUESTED"},
    "FINAL": {"APPROVED", "CHANGES_REQUESTED", "REJECTED"},
}
# States in which a decision for the gate may arrive. The states just after the
# waiting state are included so a late, contradicting click is caught as a
# conflict (and pauses the project) instead of being silently ignored.
DECISION_STATES = {
    "TOPIC": {S.WAITING_FOR_TOPIC_SELECTION, S.TOPIC_SELECTED},
    "SCRIPT": {S.WAITING_FOR_SCRIPT_APPROVAL, S.SCRIPT_APPROVED},
    "FINAL": {S.WAITING_FOR_EMAIL_APPROVAL, S.HUMAN_APPROVED, S.READY_FOR_YOUTUBE_UPLOAD},
}
VIAS = {"dashboard", "email_link", "auto_select"}


class DecisionRefused(Exception):
    pass


@dataclass
class DecisionOutcome:
    decision: Decision
    conflict: bool
    duplicate: bool = False


def current_version_for(session: Session, project: Project, gate: str) -> Optional[str]:
    """The version a decision at ``gate`` must be bound to right now (None if nothing to decide)."""
    if gate == "SCRIPT":
        script = V.latest_script(session, project.id)
        return V.script_version_key(script) if script else None
    if gate == "FINAL":
        return V.current_final_bundle(session, project).key
    raise ValueError("topic decisions are bound to a card id; use topic_version()")


def _entered_waiting_at(session: Session, project: Project):
    return session.execute(
        select(StateTransition.created_at)
        .where(StateTransition.project_id == project.id, StateTransition.to_state == S.WAITING_FOR_TOPIC_SELECTION.value)
        .order_by(StateTransition.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def record_decision(
    sm: StateMachine,
    project: Project,
    *,
    gate: str,
    decision: str,
    bound_version: str,
    actor: str,
    via: str,
    note: Optional[str] = None,
) -> DecisionOutcome:
    session = sm.session
    if gate not in ALLOWED:
        raise DecisionRefused(f"unknown gate {gate!r}")
    if decision not in ALLOWED[gate]:
        raise DecisionRefused(f"{decision!r} is not a valid decision for the {gate} gate")
    if via not in VIAS:
        raise DecisionRefused(f"unknown decision channel {via!r}")
    if project.is_sample:
        raise DecisionRefused("[SAMPLE] projects can never be approved, selected or uploaded")
    if State(project.state) not in DECISION_STATES[gate]:
        raise DecisionRefused(f"project is {project.state}; it is not waiting for a {gate} decision")

    # --- auto-select: topic step only, only when enabled, only after the deadline
    if via == "auto_select":
        studio = get_studio_settings(session)
        if gate != "TOPIC":
            raise DecisionRefused("auto-select exists only for the topic step; scripts and videos always need the owner")
        if not studio.auto_select_topic_enabled:
            raise DecisionRefused("auto-select is turned off in settings")
        entered = _entered_waiting_at(session, project)
        if entered is None or utcnow() < entered + timedelta(hours=studio.auto_select_deadline_hours):
            raise DecisionRefused("the auto-select deadline has not passed yet")

    # --- the decision must be for the exact current version
    if gate == "TOPIC":
        card_ids = {c.id: c for c in V.project_cards(session, project.id)}
        valid = {V.topic_version(cid) for cid in card_ids}
        if bound_version not in valid:
            raise DecisionRefused("that topic card does not belong to this project's current 3 cards")
        card: TopicCard = card_ids[int(bound_version.split(":")[1])]
        if card.is_sample:
            raise DecisionRefused("[SAMPLE] topic cards can never be selected")
    else:
        current = current_version_for(session, project, gate)
        if current is None:
            raise DecisionRefused(f"there is nothing to decide on for the {gate} gate (version missing or files changed)")
        if bound_version != current:
            raise DecisionRefused(
                "this decision is for an older version; the content changed since, so a new review is needed"
            )
        if gate == "SCRIPT" and V.latest_script(session, project.id).is_sample:
            raise DecisionRefused("[SAMPLE] scripts can never be approved")
        if gate == "FINAL" and V.current_final_bundle(session, project).is_sample:
            raise DecisionRefused("[SAMPLE] media can never be approved")

    active = list(
        session.execute(
            select(Decision).where(Decision.project_id == project.id, Decision.gate == gate, Decision.status == "ACTIVE")
        ).scalars()
    )
    for d in active:
        if d.bound_version == bound_version and d.decision == decision:
            return DecisionOutcome(d, conflict=False, duplicate=True)

    if gate == "TOPIC":
        conflicting = [d for d in active if d.bound_version != bound_version]
    else:
        conflicting = [d for d in active if d.bound_version == bound_version and d.decision != decision]

    new = Decision(
        project_id=project.id, gate=gate, bound_version=bound_version, decision=decision, actor=actor, via=via, note=note
    )
    session.add(new)
    if conflicting:
        for d in conflicting + [new]:
            d.status = "CONFLICTED"
        session.flush()
        sm.pause(
            project,
            actor="system",
            reason=f"Conflicting {gate} decisions for the same item "
            f"({', '.join(sorted({d.decision for d in conflicting + [new]}))}). Please decide again.",
        )
        audit(session, actor, "decision.conflict", project.id, gate=gate, version=bound_version)
        return DecisionOutcome(new, conflict=True)

    if gate == "TOPIC":
        project.selected_topic_card_id = int(bound_version.split(":")[1])
    if gate == "SCRIPT" and decision == "APPROVED":
        V.latest_script(session, project.id).locked = True
    session.flush()
    audit(session, actor, "decision.recorded", project.id, gate=gate, decision=decision, via=via, version=bound_version)
    return DecisionOutcome(new, conflict=False)
