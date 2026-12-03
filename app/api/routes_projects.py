from __future__ import annotations

import json
import secrets
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.db.models import AuditLog, Decision, Project, StateTransition
from app.pipeline.decisions import DecisionRefused, record_decision
from app.pipeline.state_machine import StateMachine, TransitionRefused
from app.pipeline.states import State
from app.security import require_admin

router = APIRouter(prefix="/api/projects")


def _sm(request: Request, session: Session) -> StateMachine:
    return StateMachine(session, request.app.state.env)


def _project(session: Session, project_id: int) -> Project:
    p = session.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "project not found")
    return p


def _summary(p: Project) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "state": p.state,
        "is_sample": p.is_sample,
        "paused": p.paused,
        "pause_reason": p.pause_reason,
        "failure_reason": p.failure_reason,
        "review_round": p.review_round,
        "created_at": p.created_at.isoformat() + "Z",
    }


def _refused(session: Session, exc: Exception, code: int = 409) -> HTTPException:
    session.commit()  # keep the audit record of the refusal
    reasons = exc.reasons if isinstance(exc, TransitionRefused) else [str(exc)]
    return HTTPException(code, {"refused": reasons})


@router.get("")
def list_projects(session: Session = Depends(get_session)) -> list[dict]:
    return [_summary(p) for p in session.execute(select(Project).order_by(Project.id.desc())).scalars()]


@router.get("/{project_id}")
def project_detail(project_id: int, session: Session = Depends(get_session)) -> dict:
    p = _project(session, project_id)
    transitions = session.execute(
        select(StateTransition).where(StateTransition.project_id == p.id).order_by(StateTransition.id)
    ).scalars()
    decisions = session.execute(select(Decision).where(Decision.project_id == p.id).order_by(Decision.id)).scalars()
    audit = session.execute(select(AuditLog).where(AuditLog.project_id == p.id).order_by(AuditLog.id)).scalars()
    return {
        **_summary(p),
        "transitions": [
            {"at": t.created_at.isoformat() + "Z", "from": t.from_state, "to": t.to_state, "actor": t.actor, "reason": t.reason, "version": t.version}
            for t in transitions
        ],
        "decisions": [
            {"gate": d.gate, "decision": d.decision, "version": d.bound_version, "via": d.via, "status": d.status, "at": d.created_at.isoformat() + "Z"}
            for d in decisions
        ],
        "audit": [{"at": a.created_at.isoformat() + "Z", "actor": a.actor, "event": a.event, "detail": json.loads(a.detail_json)} for a in audit],
    }


class SampleIn(BaseModel):
    title: str = Field("Gate test", max_length=200)


@router.post("/sample", status_code=201)
def create_sample(body: SampleIn, request: Request, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    """Create a clearly labelled [SAMPLE] project to try the gates. It can never be approved or uploaded."""
    p = _sm(request, session).create_project(f"sample:{secrets.token_hex(6)}", body.title, actor, is_sample=True)
    session.commit()
    return _summary(p)


class MoveIn(BaseModel):
    to_state: State
    reason: str = Field(min_length=3, max_length=1000)


@router.get("/{project_id}/check/{to_state}")
def check_move(project_id: int, to_state: State, request: Request, session: Session = Depends(get_session)) -> dict:
    """Would this move pass right now, and if not, why? (Changes nothing.)"""
    res = _sm(request, session).check(_project(session, project_id), to_state)
    return {"ok": res.ok, "reasons": res.reasons, "version": res.version}


@router.post("/{project_id}/transition")
def move(project_id: int, body: MoveIn, request: Request, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    p = _project(session, project_id)
    try:
        _sm(request, session).transition(p, body.to_state, actor, body.reason)
    except TransitionRefused as exc:
        raise _refused(session, exc) from exc
    session.commit()
    return _summary(p)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/{project_id}/fail")
def fail(project_id: int, body: ReasonIn, request: Request, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    p = _project(session, project_id)
    try:
        _sm(request, session).fail(p, actor, body.reason)
    except TransitionRefused as exc:
        raise _refused(session, exc) from exc
    session.commit()
    return _summary(p)


@router.post("/{project_id}/restart")
def restart(project_id: int, body: MoveIn, request: Request, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    p = _project(session, project_id)
    try:
        _sm(request, session).restart(p, body.to_state, actor, body.reason)
    except TransitionRefused as exc:
        raise _refused(session, exc) from exc
    session.commit()
    return _summary(p)


@router.post("/{project_id}/resume")
def resume(project_id: int, body: ReasonIn, request: Request, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    p = _project(session, project_id)
    try:
        _sm(request, session).resume(p, actor, body.reason)
    except TransitionRefused as exc:
        raise _refused(session, exc) from exc
    session.commit()
    return _summary(p)


class DecisionIn(BaseModel):
    gate: Literal["TOPIC", "SCRIPT", "FINAL"]
    decision: Literal["SELECTED", "APPROVED", "CHANGES_REQUESTED", "REJECTED"]
    version: str = Field(min_length=3, max_length=400)
    note: Optional[str] = Field(None, max_length=2000)


@router.post("/{project_id}/decisions")
def decide(project_id: int, body: DecisionIn, request: Request, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    """Owner decision from the dashboard (e.g. Gate 1 topic selection)."""
    p = _project(session, project_id)
    try:
        out = record_decision(
            _sm(request, session), p, gate=body.gate, decision=body.decision, bound_version=body.version,
            actor=actor, via="dashboard", note=body.note,
        )
    except DecisionRefused as exc:
        raise _refused(session, exc) from exc
    session.commit()
    return {"recorded": not out.duplicate, "conflict": out.conflict, "status": out.decision.status, "project": _summary(p)}
