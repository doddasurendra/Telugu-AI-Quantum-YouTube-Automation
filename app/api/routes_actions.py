"""Signed email action links.

GET  /actions/{token}  shows a confirmation page and changes NOTHING. Email
                       scanners and link previews open links automatically;
                       an opened email is never approval.
POST /actions/{token}  records the decision (single use), then tries the
                       matching move through the state machine (gate re-checked).
"""

from __future__ import annotations

import html

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.db.models import Project
from app.pipeline.decisions import DecisionRefused, record_decision
from app.pipeline.state_machine import StateMachine, TransitionRefused
from app.pipeline.states import State
from app.security import ACTIONS, TokenError, consume_action_token, decode_action_token

router = APIRouter()
S = State

LABELS = {
    "select_topic": "Select this topic",
    "approve_script": "Approve this script version",
    "request_script_changes": "Request changes to this script",
    "approve_final": "Approve this final video for private/unlisted upload",
    "request_final_changes": "Request changes to this video",
    "reject_final": "Reject this video",
}
# (waiting state, decision) -> next state
NEXT = {
    (S.WAITING_FOR_TOPIC_SELECTION, "SELECTED"): S.TOPIC_SELECTED,
    (S.WAITING_FOR_SCRIPT_APPROVAL, "APPROVED"): S.SCRIPT_APPROVED,
    (S.WAITING_FOR_SCRIPT_APPROVAL, "CHANGES_REQUESTED"): S.SCRIPT_DRAFT_READY,
    (S.WAITING_FOR_EMAIL_APPROVAL, "APPROVED"): S.HUMAN_APPROVED,
    (S.WAITING_FOR_EMAIL_APPROVAL, "CHANGES_REQUESTED"): S.CHANGES_REQUESTED,
    (S.WAITING_FOR_EMAIL_APPROVAL, "REJECTED"): S.REJECTED,
}


def _page(title: str, body: str, status: int = 200) -> HTMLResponse:
    doc = f"""<!DOCTYPE html><html><head><meta charset=utf-8><meta name=robots content=noindex>
<title>{html.escape(title)}</title><style>body{{font-family:system-ui,sans-serif;margin:2rem;max-width:640px}}
button{{font-size:1.1rem;padding:.6rem 1.2rem}}</style></head><body><h1>{html.escape(title)}</h1>{body}</body></html>"""
    return HTMLResponse(doc, status_code=status, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/actions/{token}", response_class=HTMLResponse)
def confirm(token: str, request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    try:
        claims = decode_action_token(session, request.app.state.env, token)
    except TokenError as exc:
        return _page("Link not valid", f"<p>{html.escape(str(exc))}</p>", 400)
    project = session.get(Project, claims.project_id)
    e = html.escape
    return _page(
        LABELS.get(claims.action, claims.action),
        f"<p>Project: <b>{e(project.title if project else '?')}</b></p>"
        f"<p>Version: <code>{e(claims.version[:120])}</code></p>"
        "<p>Nothing has been recorded yet. Press the button to confirm. This link works once.</p>"
        f"<form method=post action='/actions/{e(token)}'><button type=submit>{e(LABELS.get(claims.action, 'Confirm'))}</button></form>",
    )


@router.post("/actions/{token}", response_class=HTMLResponse)
def execute(token: str, request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    env = request.app.state.env
    try:
        claims = decode_action_token(session, env, token)
        if claims.action not in ACTIONS:
            raise TokenError("Unknown action.")
        project = session.get(Project, claims.project_id)
        if project is None:
            raise TokenError("Project not found.")
        consume_action_token(session, claims)
        gate, decision = ACTIONS[claims.action]
        sm = StateMachine(session, env)
        outcome = record_decision(
            sm, project, gate=gate, decision=decision, bound_version=claims.version, actor="owner", via="email_link"
        )
    except (TokenError, DecisionRefused) as exc:
        session.rollback()
        return _page("Not recorded", f"<p>{html.escape(str(exc))}</p>", 409)

    if outcome.conflict:
        session.commit()
        return _page(
            "Conflicting decision - project paused",
            "<p>This conflicts with an earlier decision for the same item. Neither counts. "
            "The project is paused until you decide again from the dashboard.</p>",
            409,
        )

    moved = ""
    nxt = NEXT.get((State(project.state), decision))
    if nxt is not None:
        try:
            sm.transition(project, nxt, actor="owner", reason=f"{claims.action} via signed email link")
            moved = f"<p>Project moved to <b>{html.escape(nxt.value)}</b>.</p>"
        except TransitionRefused as exc:
            moved = (
                "<p>Your decision is recorded, but the project did not move yet because: "
                f"{html.escape('; '.join(exc.reasons))}</p>"
            )
    session.commit()
    return _page("Decision recorded", f"<p>{html.escape(LABELS.get(claims.action, claims.action))}: recorded.</p>{moved}")
