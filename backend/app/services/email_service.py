"""Email Notification & 1-Click Approval Service

Sends:
1. Daily morning 3-topic shortlist to the configured reviewer email with one-click selection buttons.
2. Final video render approval email with preview, QC report, and one-click 'Approve & Upload to YouTube (the expected channel)' action.
3. Upload confirmation with YouTube and Google Drive links.
"""

from typing import List, Dict, Any, Optional
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
from backend.app.core.config import settings
from backend.app.core.security import TokenError, issue_action_token, verify_action_token
from backend.app.core.database import repo

logger = logging.getLogger(__name__)


class EmailService:
    """Manages email dispatch to the configured reviewer email with secure approval tokens."""

    def __init__(self):
        self.recipient_email = settings.REVIEWER_EMAIL
        self.channel_handle = settings.EXPECTED_CHANNEL_HANDLE
        self.base_url = settings.APP_BASE_URL
        self.smtp_host = settings.SMTP_HOST
        self.smtp_port = settings.SMTP_PORT
        self.smtp_user = settings.SMTP_USER
        self.smtp_password = settings.SMTP_PASSWORD.get_secret_value()
        self.is_configured = bool(self.smtp_password and self.smtp_host and self.recipient_email)

    def generate_action_token(self, action: str, entity_id: str, version: str = "") -> Optional[str]:
        """HMAC-signed, expiring token bound to action + object + version.
        Pre-M1 tokens were sha256(...+'secret_salt')[:16] with the salt committed
        to git, i.e. forgeable by anyone. Returns None if APP_SECRET_KEY is unset."""
        try:
            return issue_action_token(action, entity_id, version=version, reviewer=self.recipient_email)
        except TokenError as exc:
            logger.warning("action links disabled: %s", exc)
            return None

    def verify_action_token(self, token: str, action: str, entity_id: str, version: Optional[str] = None) -> bool:
        """Signature/expiry/binding check only. Replay protection (single-use
        nonce) is enforced by the caller against the used_nonces table."""
        try:
            verify_action_token(token, action, entity_id, version=version)
            return True
        except TokenError:
            return False

    async def send_daily_topics_email(self, topics: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Sends daily 3-topic shortlist to the configured reviewer email."""
        subject = f"⚛️ [Daily Topics] 3 Emerging AI & Quantum Topics for Channel {self.channel_handle}"
        
        cards_html = ""
        for i, t in enumerate(topics, 1):
            token = self.generate_action_token("select_topic", t.get("id"))
            select_url = f"{self.base_url}/api/email-action/select-topic?topic_id={t.get('id')}&token={token}"
            
            score_data = t.get("score", {})
            total_score = score_data.get("total_score", 90.0) if isinstance(score_data, dict) else getattr(score_data, "total_score", 90.0)
            
            cards_html += f"""
            <div style="background:#161d2d; border:1px solid #1e2638; border-radius:12px; padding:18px; margin-bottom:18px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="background:#00e67620; color:#00e676; padding:3px 8px; border-radius:4px; font-weight:bold; font-size:12px;">
                        TOPIC {i} • SCORE: {total_score}/100
                    </span>
                    <span style="color:#00f2fe; font-size:11px; font-weight:bold;">{t.get('story_type', 'Tech Story')}</span>
                </div>
                <h3 style="color:#f0f4f8; font-size:16px; margin:6px 0; font-family:'Noto Sans Telugu', sans-serif;">
                    {t.get('title_telugu')}
                </h3>
                <p style="color:#8a99ad; font-size:13px; margin:4px 0 10px;">
                    {t.get('title_english')}
                </p>
                <div style="background:#0d1117; padding:10px; border-radius:6px; font-size:12px; color:#c9d1d9; margin-bottom:12px;">
                    <strong>Opening Hook:</strong> "{t.get('hook')}"<br>
                    <span style="color:#00e676;">🎁 Free Giveaway Resource:</span> {t.get('giveaway_resource')}
                </div>
                <a href="{select_url}" style="background:#00f2fe; color:#000; padding:10px 18px; border-radius:6px; text-decoration:none; font-weight:bold; font-size:13px; display:inline-block;">
                    👉 Select Topic {i} & Start Production
                </a>
            </div>
            """

        html_content = f"""
        <html>
        <body style="background-color:#0a0d14; color:#f0f4f8; font-family:Arial, sans-serif; padding:24px;">
            <div style="max-width:640px; margin:0 auto; background:#121722; border:1px solid #1e2638; border-radius:14px; padding:24px;">
                <div style="border-bottom:1px solid #1e2638; padding-bottom:14px; margin-bottom:18px;">
                    <h2 style="color:#00f2fe; margin:0;">Telugu AI & Quantum Studio</h2>
                    <p style="color:#8a99ad; font-size:13px; margin:4px 0 0;">Daily Topic Shortlist for Channel: <strong>{self.channel_handle}</strong></p>
                </div>
                <p style="font-size:14px; line-height:1.5;">Hello Surendra! Here are your 3 verified candidate topics for today. Click any button below to lock the topic and start research & Telugu scripting:</p>
                {cards_html}
                <p style="color:#8a99ad; font-size:11px; margin-top:20px; border-top:1px solid #1e2638; padding-top:12px;">
                    Recipient: {self.recipient_email} | Timezone: Asia/Kolkata | 1 Video / Day Production Schedule
                </p>
            </div>
        </body>
        </html>
        """

        result = await self._dispatch_email(self.recipient_email, subject, html_content)
        await repo.log_audit(
            actor="EMAIL_SERVICE",
            action="SEND_DAILY_TOPICS_EMAIL",
            details={"recipient": self.recipient_email, "topics_count": len(topics), "dispatched": result.get("sent")}
        )
        return result

    async def send_final_video_approval_email(
        self,
        project_code: str,
        title_telugu: str,
        title_english: str,
        duration_sec: float,
        file_hash: str,
        qc_status: str,
        preview_url: str
    ) -> Dict[str, Any]:
        """Sends final video review email to the configured reviewer email with one-click approve & upload button."""
        subject = f"🎬 [APPROVAL REQUIRED] Video Ready for {self.channel_handle} ({project_code})"
        
        # Approval token is bound to the exact file hash being reviewed.
        token_approve = self.generate_action_token("approve_video", project_code, version=file_hash or "")
        approve_url = f"{self.base_url}/api/email-action/approve-video?project_code={project_code}&token={token_approve}"

        token_reject = self.generate_action_token("reject_video", project_code, version=file_hash or "")
        reject_url = f"{self.base_url}/api/email-action/reject-video?project_code={project_code}&token={token_reject}"

        html_content = f"""
        <html>
        <body style="background-color:#0a0d14; color:#f0f4f8; font-family:Arial, sans-serif; padding:24px;">
            <div style="max-width:640px; margin:0 auto; background:#121722; border:1px solid #1e2638; border-radius:14px; padding:24px;">
                <div style="border-bottom:1px solid #1e2638; padding-bottom:14px; margin-bottom:18px;">
                    <span style="background:#00e67620; color:#00e676; padding:3px 8px; border-radius:4px; font-weight:bold; font-size:12px;">
                        QC STATUS: {qc_status}
                    </span>
                    <h2 style="color:#00f2fe; margin:8px 0 2px;">Final Video Approval & YouTube Publish</h2>
                    <p style="color:#8a99ad; font-size:13px; margin:0;">Project Code: <strong>{project_code}</strong> | Target: <strong>{self.channel_handle}</strong></p>
                </div>

                <div style="background:#161d2d; border-radius:10px; padding:16px; margin-bottom:18px;">
                    <h3 style="color:#fff; margin:0 0 6px; font-size:17px;">{title_telugu}</h3>
                    <p style="color:#8a99ad; margin:0 0 10px; font-size:13px;">{title_english}</p>
                    <div style="font-size:12px; color:#c9d1d9; line-height:1.6;">
                        • <strong>Duration:</strong> {duration_sec} seconds<br>
                        • <strong>QC report:</strong> see dashboard (measured values only)<br>
                        • <strong>File SHA-256 Hash:</strong> <code style="color:#79c0ff;">{(file_hash or "NONE - no file")[:24]}...</code>
                    </div>
                </div>

                <p style="font-size:14px; line-height:1.5;">Click below to approve this video. Upon approval, it will be <strong>uploaded to YouTube channel {self.channel_handle}</strong> and <strong>archived into your Google Drive folder</strong>:</p>

                <div style="margin:22px 0; display:flex; gap:12px;">
                    <a href="{approve_url}" style="background:#00e676; color:#000; padding:12px 22px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:14px; display:inline-block;">
                        ✅ APPROVE & UPLOAD TO YOUTUBE NOW
                    </a>
                    &nbsp;&nbsp;
                    <a href="{reject_url}" style="background:#1e2638; color:#f0f4f8; padding:12px 18px; border-radius:8px; text-decoration:none; font-size:13px; display:inline-block; border:1px solid #30363d;">
                        🔄 Request Revisions
                    </a>
                </div>

                <p style="color:#8a99ad; font-size:11px; margin-top:20px; border-top:1px solid #1e2638; padding-top:12px;">
                    Recipient: {self.recipient_email} | Target Channel: {self.channel_handle} | Drive Archive: Enabled
                </p>
            </div>
        </body>
        </html>
        """

        result = await self._dispatch_email(self.recipient_email, subject, html_content)
        await repo.log_audit(
            actor="EMAIL_SERVICE",
            action="SEND_VIDEO_APPROVAL_EMAIL",
            details={"recipient": self.recipient_email, "project_code": project_code, "dispatched": result.get("sent")}
        )
        return result

    async def _dispatch_email(self, to_email: str, subject: str, html_body: str) -> Dict[str, Any]:
        """Dispatches email via SMTP or records to log in test/sandbox mode."""
        if not self.is_configured:
            logger.info("[EMAIL NOT_CONFIGURED] email NOT sent: %s", subject)
            return {
                "sent": False,
                "mode": "NOT_CONFIGURED",
                "recipient": to_email or None,
                "subject": subject,
                "message": "Email was NOT sent. Configure SMTP_HOST, SMTP_USER, SMTP_PASSWORD and REVIEWER_EMAIL in .env."
            }

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.smtp_user
            msg["To"] = to_email
            msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.sendmail(self.smtp_user, [to_email], msg.as_string())

            logger.info(f"[EMAIL LIVE] Sent email to {to_email}: {subject}")
            return {"sent": True, "mode": "LIVE_SMTP", "recipient": to_email, "subject": subject}
        except Exception as e:
            logger.error(f"[EMAIL ERROR] Failed to send email: {e}")
            return {"sent": False, "error": str(e), "mode": "LIVE_FAILED"}


email_service = EmailService()
