"""WhatsApp Business Platform (official Cloud API) sender + delivery-status handling.

Rules (Part D4):
- Official Graph API only. No WhatsApp Web automation / personal-account hacks.
- Every send is recorded as a `Notification` row with the REAL outcome:
    NOT_CONFIGURED  credentials missing, nothing was sent
    FAILED          Meta rejected the request / network error / later webhook "failed"
    SENT            Meta accepted the message (has a wamid). NOT proof of delivery.
    DELIVERED       a signed webhook said "delivered" (or "read")
- Delivery/read receipts update notification status ONLY. They are never an
  approval. Incoming replies are not parsed as approvals either: approvals
  happen through signed, version-bound action links (core/security.py).
- The access token is sent only in the Authorization header and never logged
  or stored in error text.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

import requests
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings as default_settings
from backend.app.db.models import Notification

logger = logging.getLogger("studio.whatsapp")

GRAPH_BASE = "https://graph.facebook.com"
# Meta pre-approves this template on every test number; used for connectivity tests only.
CONNECTIVITY_TEMPLATE = ("hello_world", "en_US")

_STATUS_RANK = {"NOT_CONFIGURED": 0, "PENDING": 0, "FAILED": 1, "SENT": 2, "DELIVERED": 3}
# Meta webhook status -> our Notification.status ("read" implies delivered; it is NOT approval)
_WEBHOOK_MAP = {"sent": "SENT", "delivered": "DELIVERED", "read": "DELIVERED", "failed": "FAILED"}


class WhatsAppConfigError(ValueError):
    pass


def normalize_recipient(number: str) -> str:
    """'+91 70936 40044' -> '917093640044'. Requires country code (10-15 digits)."""
    digits = re.sub(r"\D", "", number or "")
    if not (10 <= len(digits) <= 15) or not (number or "").strip().startswith("+"):
        raise WhatsAppConfigError("Recipient must be in international format, e.g. +91XXXXXXXXXX")
    return digits


def mask_number(number: str) -> str:
    d = re.sub(r"\D", "", number or "")
    return f"+{d[:2]}******{d[-2:]}" if len(d) >= 6 else "***"


@dataclass
class SendResult:
    status: str                       # SENT | FAILED | NOT_CONFIGURED
    message_id: Optional[str] = None
    error: Optional[str] = None


class WhatsAppCloudClient:
    def __init__(self, cfg=None, post: Optional[Callable[..., Any]] = None, timeout: float = 15.0):
        self.cfg = cfg or default_settings
        self._post = post or requests.post
        self.timeout = timeout

    # --- configuration ------------------------------------------------------
    def _token(self) -> str:
        return self.cfg.WHATSAPP_CLOUD_API_TOKEN.get_secret_value()

    def is_configured(self) -> bool:
        return bool(self._token() and self.cfg.WHATSAPP_PHONE_NUMBER_ID and self.cfg.REVIEWER_WHATSAPP_NUMBER)

    def _url(self) -> str:
        pid = self.cfg.WHATSAPP_PHONE_NUMBER_ID
        if not re.fullmatch(r"\d{5,30}", pid or ""):
            raise WhatsAppConfigError("WHATSAPP_PHONE_NUMBER_ID must be the numeric id from Meta's API Setup page")
        ver = self.cfg.WHATSAPP_GRAPH_API_VERSION
        if not re.fullmatch(r"v\d+\.\d+", ver or ""):
            raise WhatsAppConfigError("WHATSAPP_GRAPH_API_VERSION must look like v23.0")
        return f"{GRAPH_BASE}/{ver}/{pid}/messages"

    # --- sending ------------------------------------------------------------
    def send_template(self, to: str, template: str, language: str,
                      body_params: Optional[List[str]] = None) -> SendResult:
        if not self.is_configured():
            return SendResult("NOT_CONFIGURED", error="WhatsApp Cloud API credentials or reviewer number missing")
        try:
            url = self._url()
            recipient = normalize_recipient(to)
        except WhatsAppConfigError as exc:
            return SendResult("FAILED", error=str(exc))

        tpl: Dict[str, Any] = {"name": template, "language": {"code": language}}
        if body_params:
            tpl["components"] = [{"type": "body",
                                  "parameters": [{"type": "text", "text": str(p)} for p in body_params]}]
        payload = {"messaging_product": "whatsapp", "recipient_type": "individual",
                   "to": recipient, "type": "template", "template": tpl}
        try:
            resp = self._post(url, json=payload, timeout=self.timeout,
                              headers={"Authorization": f"Bearer {self._token()}",
                                       "Content-Type": "application/json"})
        except requests.RequestException as exc:
            # Exception text can include the URL but never the header token.
            return SendResult("FAILED", error=f"network error: {type(exc).__name__}")

        try:
            body = resp.json()
        except ValueError:
            body = {}
        if 200 <= resp.status_code < 300:
            msgs = body.get("messages") or []
            wamid = msgs[0].get("id") if msgs and isinstance(msgs[0], dict) else None
            if not wamid:
                return SendResult("FAILED", error="Meta returned success without a message id")
            return SendResult("SENT", message_id=wamid)
        err = body.get("error") or {}
        return SendResult("FAILED", error=f"HTTP {resp.status_code}: {err.get('message', 'unknown error')} "
                                          f"(code {err.get('code', '?')})"[:500])


def send_and_record(db: Session, *, kind: str, template: str, language: str,
                    body_params: Optional[List[str]] = None, project_id: Optional[str] = None,
                    object_version: Optional[str] = None, client: Optional[WhatsAppCloudClient] = None,
                    to: Optional[str] = None) -> Notification:
    """Send one template message and persist the real outcome as a Notification row."""
    client = client or WhatsAppCloudClient()
    recipient = to or client.cfg.REVIEWER_WHATSAPP_NUMBER
    result = client.send_template(recipient, template, language, body_params)
    n = Notification(id=f"NTF-{uuid.uuid4().hex[:16]}", project_id=project_id, channel="WHATSAPP", kind=kind,
                     object_version=object_version, status=result.status,
                     provider_message_id=result.message_id, error=result.error)
    db.add(n)
    db.flush()
    logger.info("whatsapp send", extra={"ctx": {"kind": kind, "status": result.status,
                                                "to": mask_number(recipient), "notification_id": n.id}})
    return n


def send_review_notice(db: Session, *, project_id: str, object_version: str, project_code: str,
                       review_url: str, client: Optional[WhatsAppCloudClient] = None) -> Notification:
    """Final-review notice. Requires an approved template with 2 body variables:
    {{1}} project code, {{2}} review link. Without one, records NOT_CONFIGURED (nothing sent)."""
    client = client or WhatsAppCloudClient()
    tpl = client.cfg.WHATSAPP_REVIEW_TEMPLATE_NAME
    if not tpl:
        n = Notification(id=f"NTF-{uuid.uuid4().hex[:16]}", project_id=project_id, channel="WHATSAPP",
                         kind="FINAL_REVIEW", object_version=object_version, status="NOT_CONFIGURED",
                         error="WHATSAPP_REVIEW_TEMPLATE_NAME not set (needs a Meta-approved template)")
        db.add(n)
        db.flush()
        return n
    return send_and_record(db, kind="FINAL_REVIEW", template=tpl, language=client.cfg.WHATSAPP_TEMPLATE_LANGUAGE,
                           body_params=[project_code, review_url], project_id=project_id,
                           object_version=object_version, client=client)


# --- webhooks ---------------------------------------------------------------

def verify_signature(raw_body: bytes, header: Optional[str], app_secret: str) -> bool:
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header[len("sha256="):], expected)


def apply_status_webhook(db: Session, payload: Dict[str, Any]) -> Dict[str, int]:
    """Apply delivery statuses from a (signature-verified) webhook payload.

    Status only moves forward (SENT -> DELIVERED); a later 'failed' overrides SENT
    but never DELIVERED. Incoming user messages are counted, not interpreted.
    """
    updated = ignored = incoming = 0
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            incoming += len(value.get("messages") or [])
            for st in value.get("statuses") or []:
                new = _WEBHOOK_MAP.get(str(st.get("status", "")).lower())
                wamid = st.get("id")
                n = db.execute(select(Notification).where(
                    Notification.provider_message_id == wamid,
                    Notification.channel == "WHATSAPP")).scalar_one_or_none() if wamid else None
                if not new or n is None:
                    ignored += 1
                    continue
                if new == "FAILED":
                    if n.status == "DELIVERED":
                        ignored += 1
                        continue
                    errs = st.get("errors") or [{}]
                    n.error = f"webhook failed: {errs[0].get('title', '')} (code {errs[0].get('code', '?')})"[:500]
                    n.status = "FAILED"
                elif _STATUS_RANK[new] > _STATUS_RANK.get(n.status, 0):
                    n.status = new
                else:
                    ignored += 1
                    continue
                updated += 1
    db.flush()
    return {"updated": updated, "ignored": ignored, "incoming_messages_not_processed": incoming}
