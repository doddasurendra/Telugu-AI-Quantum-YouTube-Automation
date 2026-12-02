"""WhatsApp Cloud API routes.

- POST /api/notifications/whatsapp/test   (admin token) sends Meta's pre-approved
  `hello_world` template to REVIEWER_WHATSAPP_NUMBER and records the real result.
- GET  /webhooks/whatsapp                 Meta verification handshake.
- POST /webhooks/whatsapp                 Delivery-status updates, accepted only
  with a valid X-Hub-Signature-256. Lives outside /api because Meta cannot send
  the studio admin token; the HMAC signature is its authentication instead.
"""

from __future__ import annotations

import hmac
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from backend.app.adapters.whatsapp_cloud import (CONNECTIVITY_TEMPLATE, apply_status_webhook, mask_number,
                                                 send_and_record, verify_signature)
from backend.app.core.config import settings
from backend.app.db.session import session_scope

api_router = APIRouter(prefix="/notifications/whatsapp", tags=["whatsapp"])
webhook_router = APIRouter(prefix="/webhooks/whatsapp", tags=["whatsapp-webhook"])


@api_router.post("/test")
def send_test_message():
    if "WHATSAPP" not in settings.REVIEW_NOTIFICATION_CHANNELS:
        raise HTTPException(409, "WhatsApp is disabled (not in REVIEW_NOTIFICATION_CHANNELS); nothing sent")
    name, lang = CONNECTIVITY_TEMPLATE
    with session_scope() as db:
        n = send_and_record(db, kind="CONNECTIVITY_TEST", template=name, language=lang)
        out = {"notification_id": n.id, "status": n.status, "provider_message_id": n.provider_message_id,
               "error": n.error, "to": mask_number(settings.REVIEWER_WHATSAPP_NUMBER),
               "note": "SENT means Meta accepted it. DELIVERED needs the webhook. Neither is an approval."}
    return out


@api_router.get("/history")
def list_notifications(limit: int = 20):
    from sqlalchemy import select
    from backend.app.db.models import Notification
    with session_scope() as db:
        rows = db.execute(select(Notification).where(Notification.channel == "WHATSAPP")
                          .order_by(Notification.created_at.desc()).limit(min(max(limit, 1), 100))).scalars()
        return [{"id": r.id, "kind": r.kind, "status": r.status, "project_id": r.project_id,
                 "provider_message_id": r.provider_message_id, "error": r.error,
                 "created_at": r.created_at.isoformat()} for r in rows]


@webhook_router.get("")
def verify_webhook(request: Request):
    expected = settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN.get_secret_value()
    if not expected:
        raise HTTPException(503, "WHATSAPP_WEBHOOK_VERIFY_TOKEN not configured")
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token", ""), expected):
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "verification failed")


@webhook_router.post("")
async def receive_webhook(request: Request):
    secret = settings.WHATSAPP_APP_SECRET.get_secret_value()
    if not secret:
        raise HTTPException(503, "WHATSAPP_APP_SECRET not configured; webhook disabled")
    raw = await request.body()
    if not verify_signature(raw, request.headers.get("x-hub-signature-256"), secret):
        raise HTTPException(401, "invalid signature")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "invalid JSON")
    with session_scope() as db:
        return apply_status_webhook(db, payload)
