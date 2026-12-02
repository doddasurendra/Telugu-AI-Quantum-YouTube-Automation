"""YouTube Data API v3 Adapter

Handles OAuth 2.0 authorization for channel the expected channel,
resumable uploads via googleapiclient, metadata packaging, thumbnail setting,
and status verification.
Dynamically reloads .env credentials so newly authorized tokens take effect immediately.
"""

from typing import Dict, Any, Optional
import os
import logging
from pathlib import Path
from dotenv import dotenv_values
from backend.app.core.config import settings

logger = logging.getLogger(__name__)
ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
ENV_PATH = ROOT_DIR / ".env"


class YouTubeAdapter:
    """Provider-independent adapter for YouTube Data API v3 targeting the expected channel."""

    def __init__(self):
        self.channel_handle = settings.EXPECTED_CHANNEL_HANDLE
        self.channel_title = settings.EXPECTED_CHANNEL_HANDLE
        self._load_credentials()

    def _load_credentials(self):
        env_vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
        self.client_id = (env_vals.get("YOUTUBE_CLIENT_ID") or settings.YOUTUBE_CLIENT_ID or "").strip()
        self.client_secret = (env_vals.get("YOUTUBE_CLIENT_SECRET") or settings.YOUTUBE_CLIENT_SECRET.get_secret_value() or "").strip()
        self.refresh_token = (env_vals.get("YOUTUBE_REFRESH_TOKEN") or settings.YOUTUBE_REFRESH_TOKEN.get_secret_value() or "").strip()
        self.is_connected = bool(self.client_id and self.client_secret and self.refresh_token)
        self.verified_channel_id = (env_vals.get("YOUTUBE_VERIFIED_CHANNEL_ID") or "").strip()

    def get_connection_status(self) -> Dict[str, Any]:
        self._load_credentials()
        return {
            "platform": "YouTube Data API v3",
            "channel_handle": self.channel_handle,
            "channel_title": self.channel_title,
            "connected": self.is_connected,
            "has_client_credentials": bool(self.client_id and self.client_secret),
            "verified_channel_id": self.verified_channel_id or None,
            "status": ("CHANNEL_VERIFIED" if (self.is_connected and self.verified_channel_id)
                       else "CREDENTIALS_PRESENT_UNVERIFIED" if self.is_connected else "NOT_CONNECTED"),
            "default_visibility": settings.DEFAULT_UPLOAD_VISIBILITY.value,
            "public_publishing_enabled": settings.PUBLIC_PUBLISHING_ENABLED,
            "auth_instructions": (
                f"Open /api/delivery/youtube/connect and sign in with the account that owns {self.channel_handle}. "
                "The token is saved only if the connected channel matches."
            )
        }

    async def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: list,
        visibility: str = "private",
        thumbnail_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Uploads video to the expected channel channel using official resumable protocol."""
        self._load_credentials()

        # Resolve absolute video path
        if not os.path.isabs(video_path):
            resolved_video = os.path.normpath(os.path.join(str(ROOT_DIR), video_path.lstrip("/")))
        else:
            resolved_video = video_path

        if visibility == "public" and not settings.PUBLIC_PUBLISHING_ENABLED:
            return {"success": False, "is_mock": False, "video_id": None, "url": None,
                    "status": "PUBLIC_PUBLISHING_DISABLED",
                    "error": "Public uploads are disabled until PUBLIC_PUBLISHING_ENABLED=true is set by the owner."}

        if not self.is_connected:
            logger.warning(
                f"[OAUTH REQUIRED] Cannot upload to YouTube live without OAuth refresh token for {self.channel_handle}. "
                f"Video is preserved locally at: {resolved_video}"
            )
            return {
                "success": False,
                "is_mock": True,
                "channel_handle": self.channel_handle,
                "video_id": None,
                "url": None,
                "local_video_path": resolved_video,
                "visibility": visibility,
                "status": "OAUTH_REQUIRED",
                "message": (
                    f"Video rendered successfully at '{resolved_video}'. "
                    f"Complete Google OAuth sign-in to enable live uploads to {self.channel_handle}."
                )
            }

        # Single choke point (Part D1): never upload unless OAuth verified the
        # connected channel against EXPECTED_CHANNEL_HANDLE.
        if not self.verified_channel_id:
            return {
                "success": False,
                "is_mock": False,
                "channel_handle": self.channel_handle,
                "video_id": None,
                "url": None,
                "status": "CHANNEL_NOT_VERIFIED",
                "error": f"No channel verified as {self.channel_handle}; reconnect via /api/delivery/youtube/connect.",
            }

        if not os.path.exists(resolved_video):
            return {
                "success": False,
                "is_mock": False,
                "channel_handle": self.channel_handle,
                "video_id": None,
                "url": None,
                "error": f"Video file not found at {resolved_video}",
                "status": "FILE_NOT_FOUND"
            }

        # Real Live YouTube API Upload via google-api-python-client
        try:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload

            creds = Credentials(
                None,
                refresh_token=self.refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=self.client_id,
                client_secret=self.client_secret
            )

            youtube = build("youtube", "v3", credentials=creds)

            body = {
                "snippet": {
                    "title": title[:100],
                    "description": description[:5000],
                    "tags": tags,
                    "categoryId": "28"  # Science & Technology
                },
                "status": {
                    "privacyStatus": visibility,
                    "selfDeclaredMadeForKids": False
                }
            }

            media = MediaFileUpload(resolved_video, chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/mp4")
            request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    logger.info(f"YouTube upload progress: {int(status.progress() * 100)}%")

            real_video_id = response.get("id")
            real_url = f"https://www.youtube.com/watch?v={real_video_id}"

            logger.info(f"[YOUTUBE LIVE SUCCESS] Video uploaded live to {self.channel_handle}: {real_url}")
            return {
                "success": True,
                "is_mock": False,
                "channel_handle": self.channel_handle,
                "video_id": real_video_id,
                "url": real_url,
                "local_video_path": resolved_video,
                "visibility": visibility,
                "status": "LIVE_UPLOADED",
                "message": f"Successfully uploaded live to {self.channel_handle}!"
            }
        except Exception as e:
            logger.error(f"[YOUTUBE UPLOAD ERROR] {e}")
            return {
                "success": False,
                "is_mock": False,
                "channel_handle": self.channel_handle,
                "video_id": None,
                "url": None,
                "error": str(e),
                "local_video_path": resolved_video,
                "status": "UPLOAD_FAILED"
            }
