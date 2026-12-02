"""Honest health / integration status.

Status vocabulary (never claims more than was actually checked):
  NOT_CONNECTED        required credentials are missing
  CONFIGURED_UNVERIFIED credentials present, no live API call made yet
  NOT_IMPLEMENTED      integration code does not exist yet (milestone noted)
  AVAILABLE / MISSING  local tools (ffmpeg, ffprobe)
  OK / ERROR           checked just now
"""

from __future__ import annotations

import shutil
from typing import Any, Dict

from backend.app.core.config import settings


def _has(secret) -> bool:
    return bool(secret.get_secret_value() if hasattr(secret, "get_secret_value") else secret)


def _cred(present: bool, milestone: str, needs: str, implemented: bool = True) -> Dict[str, Any]:
    if not implemented:
        return {"status": "NOT_IMPLEMENTED", "milestone": milestone, "needs": needs,
                "credentials_present": present}
    return {"status": "CONFIGURED_UNVERIFIED" if present else "NOT_CONNECTED", "milestone": milestone, "needs": needs}


def _whatsapp_status() -> Dict[str, Any]:
    """VERIFIED only after a test message was actually DELIVERED (signed webhook)."""
    s = settings
    if "WHATSAPP" not in s.REVIEW_NOTIFICATION_CHANNELS:
        return {"status": "DISABLED", "milestone": "M5",
                "needs": "Add WHATSAPP to REVIEW_NOTIFICATION_CHANNELS to enable (sender already built)"}
    present = _has(s.WHATSAPP_CLOUD_API_TOKEN) and bool(s.WHATSAPP_PHONE_NUMBER_ID) and bool(s.REVIEWER_WHATSAPP_NUMBER)
    out = _cred(present, "M5", "WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_CLOUD_API_TOKEN, REVIEWER_WHATSAPP_NUMBER")
    last = None
    try:
        from sqlalchemy import select
        from backend.app.db.models import Notification
        from backend.app.db.session import session_scope
        with session_scope() as db:
            row = db.execute(select(Notification).where(Notification.channel == "WHATSAPP",
                                                        Notification.kind == "CONNECTIVITY_TEST")
                             .order_by(Notification.created_at.desc()).limit(1)).scalar_one_or_none()
            last = row.status if row else None
    except Exception:  # noqa: BLE001 - health must never crash
        last = "UNKNOWN"
    if present and last == "DELIVERED":
        out["status"] = "VERIFIED"
    out.update({
        "last_test_message": last,
        "webhook_configured": _has(s.WHATSAPP_APP_SECRET) and _has(s.WHATSAPP_WEBHOOK_VERIFY_TOKEN),
        "review_template_configured": bool(s.WHATSAPP_REVIEW_TEMPLATE_NAME),
    })
    return out


def integration_status() -> Dict[str, Any]:
    s = settings
    return {
        "youtube": {
            **_cred(bool(s.YOUTUBE_CLIENT_ID and _has(s.YOUTUBE_CLIENT_SECRET) and _has(s.YOUTUBE_REFRESH_TOKEN)),
                    "M6", "YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, OAuth consent -> YOUTUBE_REFRESH_TOKEN"),
            "expected_channel_handle": s.EXPECTED_CHANNEL_HANDLE,
            "channel_verified": False,  # set only after channels.list(mine=true) matches (M6)
            "public_publishing_enabled": s.PUBLIC_PUBLISHING_ENABLED,
        },
        "llm": _cred(_has(s.ANTHROPIC_API_KEY) or _has(s.GEMINI_API_KEY) or _has(s.OPENAI_API_KEY),
                     "M2/M3", "ANTHROPIC_API_KEY (recommended) or another provider key", implemented=False),
        "search_news": _cred(_has(s.SEARCH_API_KEY), "M2", "SEARCH_PROVIDER + SEARCH_API_KEY", implemented=False),
        "email_smtp": _cred(bool(s.SMTP_HOST and s.SMTP_USER and _has(s.SMTP_PASSWORD) and s.REVIEWER_EMAIL),
                            "M5", "SMTP_HOST, SMTP_USER, SMTP_PASSWORD (app password), REVIEWER_EMAIL"),
        "whatsapp_cloud_api": _whatsapp_status(),
        "voice_tts": _cred(_has(s.ELEVENLABS_API_KEY), "M4", "Telugu-capable TTS / authorized voice clone",
                           implemented=False),
        "avatar_heygen": _cred(_has(s.HEYGEN_API_KEY), "M4 (optional avatar mode)", "HEYGEN_API_KEY + consent",
                               implemented=False),
        "google_drive": _cred(bool(s.GOOGLE_DRIVE_FOLDER_ID), "M7", "Drive OAuth scope + folder id",
                              implemented=False),
        "notion": _cred(_has(s.NOTION_API_KEY), "M7", "NOTION_API_KEY + NOTION_DATABASE_ID", implemented=False),
        "instagram": {"status": "NOT_IMPLEMENTED", "milestone": "post-M7 (optional)",
                      "needs": "Instagram professional account + Graph API content publishing permission"},
        "ffmpeg": {"status": "AVAILABLE" if shutil.which("ffmpeg") else "MISSING",
                   "needs": "Install FFmpeg and add to PATH (required for M4 render + M5 QC)"},
        "ffprobe": {"status": "AVAILABLE" if shutil.which("ffprobe") else "MISSING"},
        "security": {
            "app_secret_key": "SET" if len(s.APP_SECRET_KEY.get_secret_value()) >= 32 else "MISSING (action tokens disabled)",
            "studio_admin_token": "SET" if _has(s.STUDIO_ADMIN_TOKEN) else "MISSING (state-changing API disabled)",
        },
    }


def database_status() -> Dict[str, Any]:
    from backend.app.db.session import current_revision, head_revision
    try:
        cur, head = current_revision(), head_revision()
        return {"status": "OK" if cur == head else "MIGRATION_REQUIRED", "revision": cur, "head": head}
    except Exception as exc:  # noqa: BLE001
        return {"status": "ERROR", "error": type(exc).__name__}
