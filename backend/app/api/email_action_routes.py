"""Email action links.

Tokens are HMAC-signed, expiring, bound to action + object (+ version) and
single-use (nonce recorded in `used_nonces`).

`approve-video` is DISABLED until Milestone 5. Pre-M1 a GET on this link
(with a forgeable token) approved AND uploaded the video in one step without
checking the file hash. Part D4 requires authenticated reviewer identity and
approval bound to the exact video hash + metadata version; that flow is built
in M5 and will replace this endpoint.
"""

import html

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.exc import IntegrityError

from backend.app.core.security import TokenError, verify_action_token
from backend.app.db.models import UsedNonce
from backend.app.db.session import session_scope
from backend.app.services.orchestrator import orchestrator

router = APIRouter(prefix="/email-action", tags=["Email Actions"])


def _consume(token: str, action: str, object_id: str) -> None:
    try:
        claims = verify_action_token(token, action, object_id)
    except TokenError as exc:
        raise HTTPException(status_code=403, detail=f"Invalid action token: {exc}") from exc
    try:
        with session_scope() as db:
            db.add(UsedNonce(nonce=claims.nonce))
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="This link has already been used.") from exc


def _page(title: str, body: str) -> str:
    return (f"<html><body style='background:#0a0d14;color:#f0f4f8;font-family:sans-serif;padding:40px'>"
            f"<h2>{html.escape(title)}</h2><p>{html.escape(body)}</p>"
            f"<p><a style='color:#00f2fe' href='/'>Open dashboard</a></p></body></html>")


@router.get("/select-topic", response_class=HTMLResponse)
async def select_topic_from_email(topic_id: str = Query(...), token: str = Query(...)):
    _consume(token, "select_topic", topic_id)
    try:
        res = await orchestrator.gate_1_select_topic(topic_id, actor="email-link")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e)) from e
    t = res.get("topic", {})
    note = " (SAMPLE DATA - not a real topic)" if t.get("is_mock") else ""
    return _page("Topic selected", f"{t.get('title_english', topic_id)}{note}. Project {res.get('project_code')}.")


@router.get("/approve-video", response_class=HTMLResponse)
async def approve_video_from_email(project_code: str = Query(...), token: str = Query(...)):
    raise HTTPException(
        status_code=410,
        detail=("One-click email approve-and-upload is disabled. Final approval must be authenticated and bound "
                "to the exact video hash + metadata version (Milestone 5). No upload was performed."),
    )


@router.get("/reject-video", response_class=HTMLResponse)
async def reject_video_from_email(project_code: str = Query(...), token: str = Query(...)):
    _consume(token, "reject_video", project_code)
    await orchestrator.gate_3_final_approval(decision="REJECTED", actor="email-link")
    return _page("Revisions requested", f"Project {project_code}: publishing is paused.")
