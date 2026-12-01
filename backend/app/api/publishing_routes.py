"""Delivery & YouTube Publishing API Routes

Built-in 1-click Google OAuth2 connection flow directly on FastAPI (port 8500):
- GET /api/delivery/youtube/connect  -> Redirects to Google OAuth with account picker + login_hint=sdodda073@gmail.com
- GET /api/delivery/youtube/callback -> Exchanges code for permanent YOUTUBE_REFRESH_TOKEN, saves to .env, redirects to Dashboard
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse, HTMLResponse
from typing import Dict, Any, Optional
import os
import secrets
import urllib.parse
from pathlib import Path
import requests
from dotenv import dotenv_values, set_key

from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo
from backend.app.core.config import settings

router = APIRouter(prefix="/delivery", tags=["Delivery & Publishing"])

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
ENV_PATH = ROOT_DIR / ".env"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.readonly"
]

REDIRECT_URI = "http://localhost:8500/api/delivery/youtube/callback"

_oauth_state = {
    "valid_states": set(),
    "last_error": None,
    "connected_channel": None,
}


@router.get("/youtube/connect")
async def connect_youtube_oauth():
    """Redirects browser to Google OAuth consent screen with account chooser for sdodda073@gmail.com."""
    env_vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    client_id = (env_vals.get("YOUTUBE_CLIENT_ID") or settings.YOUTUBE_CLIENT_ID or "").strip()
    client_secret = (env_vals.get("YOUTUBE_CLIENT_SECRET") or settings.YOUTUBE_CLIENT_SECRET or "").strip()

    if not client_id or not client_secret:
        raise HTTPException(status_code=400, detail="YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET must be set in .env")

    state = secrets.token_urlsafe(24)
    _oauth_state["valid_states"].add(state)

    auth_params = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "select_account consent",
        "login_hint": settings.NOTIFICATION_EMAIL,
        "state": state,
        "include_granted_scopes": "true",
    }
    auth_url = "https://accounts.google.com/o/oauth2/auth?" + urllib.parse.urlencode(auth_params)
    return RedirectResponse(url=auth_url)


@router.get("/youtube/callback", response_class=HTMLResponse)
async def youtube_oauth_callback(
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
):
    """Handles Google OAuth callback directly on http://localhost:8500/api/delivery/youtube/callback."""
    if error:
        _oauth_state["last_error"] = error
        return HTMLResponse(
            status_code=400,
            content=(
                f"<html><body style='background:#0a0d14;color:#fff;font-family:sans-serif;padding:40px;text-align:center;'>"
                f"<h2 style='color:#ff5252;'>Google Authorization Error: {error}</h2>"
                f"<p><a href='/' style='color:#00f2fe;'>Return to Studio Dashboard</a></p>"
                f"</body></html>"
            ),
        )

    if not code:
        return HTMLResponse(
            status_code=400,
            content="<html><body style='background:#0a0d14;color:#fff;font-family:sans-serif;padding:40px;text-align:center;'><h3>Missing authorization code.</h3><a href='/api/delivery/youtube/connect' style='color:#00f2fe;'>Try again</a></body></html>",
        )

    env_vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    client_id = (env_vals.get("YOUTUBE_CLIENT_ID") or settings.YOUTUBE_CLIENT_ID or "").strip()
    client_secret = (env_vals.get("YOUTUBE_CLIENT_SECRET") or settings.YOUTUBE_CLIENT_SECRET or "").strip()

    token_resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )

    if token_resp.status_code != 200:
        _oauth_state["last_error"] = token_resp.text
        return HTMLResponse(
            status_code=500,
            content=(
                f"<html><body style='background:#0a0d14;color:#fff;font-family:sans-serif;padding:40px;'>"
                f"<h2 style='color:#ff5252;'>Token Exchange Failed</h2><pre>{token_resp.text}</pre>"
                f"<p><a href='/' style='color:#00f2fe;'>Back to Dashboard</a></p>"
                f"</body></html>"
            ),
        )

    tokens = token_resp.json()
    refresh_token = tokens.get("refresh_token")
    access_token = tokens.get("access_token")

    if refresh_token:
        set_key(str(ENV_PATH), "YOUTUBE_REFRESH_TOKEN", refresh_token)
        orchestrator.youtube._load_credentials()
        _oauth_state["last_error"] = None

    # Verify channel title
    ch_label = settings.YOUTUBE_CHANNEL_HANDLE
    try:
        ch_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        items = ch_resp.json().get("items", [])
        if items:
            sn = items[0]["snippet"]
            ch_label = f"{sn.get('title')} ({sn.get('customUrl', settings.YOUTUBE_CHANNEL_HANDLE)})"
            _oauth_state["connected_channel"] = ch_label
    except Exception:
        pass

    return HTMLResponse(
        content=f"""
        <html>
        <head><meta http-equiv="refresh" content="2;url=/" /></head>
        <body style="background:#0a0d14;color:#f0f4f8;font-family:sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;">
          <div style="background:#121722;border:1px solid #00e676;border-radius:14px;padding:32px;text-align:center;max-width:500px;">
            <h2 style="color:#00e676;margin-top:0;">YouTube Connected Successfully!</h2>
            <p style="color:#c9d1d9;">Connected Channel: <strong>{ch_label}</strong></p>
            <p style="color:#8a99ad;font-size:13px;">Permanent refresh token saved securely. Redirecting to your Studio Dashboard...</p>
            <a href="/" style="display:inline-block;margin-top:12px;background:#00f2fe;color:#000;padding:10px 22px;border-radius:8px;text-decoration:none;font-weight:bold;">Open Studio Dashboard</a>
          </div>
        </body>
        </html>
        """
    )


@router.get("/status")
async def get_delivery_status():
    """Returns live connection status for YouTube channel and Drive folder."""
    yt_status = orchestrator.youtube.get_connection_status()
    render_file = os.path.join(str(ROOT_DIR), "storage", "renders", "ASTRA-2026-001.mp4")
    file_exists = os.path.exists(render_file)
    file_size_mb = round(os.path.getsize(render_file) / (1024 * 1024), 1) if file_exists else 0.0

    return {
        "youtube": yt_status,
        "redirect_uri": REDIRECT_URI,
        "connected_channel": _oauth_state.get("connected_channel"),
        "last_oauth_error": _oauth_state.get("last_error"),
        "video_file": {
            "path": render_file,
            "exists": file_exists,
            "size_mb": file_size_mb
        },
        "drive_folder": settings.GOOGLE_DRIVE_FOLDER_NAME
    }


@router.get("/packages")
async def list_packages():
    pkgs = await repo.list_all("publish_records")
    return pkgs


@router.get("/leads")
async def list_leads():
    leads = await repo.list_all("leads")
    return leads


@router.post("/open-render-folder")
async def open_render_folder():
    """Opens File Explorer directly to the folder containing the finished MP4 video."""
    target_dir = os.path.join(str(ROOT_DIR), "storage", "renders")
    if os.path.exists(target_dir):
        try:
            os.startfile(target_dir)
            return {"success": True, "opened": target_dir}
        except Exception as e:
            return {"success": False, "error": str(e)}
    return {"success": False, "error": "Folder not found"}


@router.post("/record-keyword-comment")
async def record_comment(payload: Dict[str, Any]):
    """Compliant Slide 15 'Comment FREE' lead entry."""
    project_code = payload.get("project_code", "ASTRA-001")
    viewer = payload.get("viewer_handle", "@tech_learner_telugu")
    comment = payload.get("comment_text", "FREE")
    lead = await orchestrator.delivery.record_free_keyword_comment(
        project_code=project_code,
        viewer_handle=viewer,
        comment_text=comment
    )
    return lead


@router.post("/youtube/upload-test")
async def upload_youtube_test(payload: Dict[str, Any]):
    """Performs real YouTube upload or reports exact OAuth status."""
    project_code = payload.get("project_code", "ASTRA-2026-001")
    visibility = payload.get("visibility", settings.DEFAULT_UPLOAD_VISIBILITY)
    title = payload.get("title", f"ఇండియాలో AI ఏజెంట్ల వల్ల ఐటీ ఉద్యోగాల మార్పులు [{project_code}]")

    video_path = f"storage/renders/{project_code}.mp4"

    res = await orchestrator.youtube.upload_video(
        video_path=video_path,
        title=title,
        description=(
            "0:00 - Introduction & Hook\n"
            "0:30 - What is QAOA & QUBO?\n"
            "2:15 - Live Simulator Demo on Laptop\n"
            "5:00 - AI & Quantum Job Opportunities in India\n"
            "7:15 - Free Resources & Code Template\n\n"
            "🎁 Want the free guide? Comment 'FREE' below!"
        ),
        tags=["Telugu Tech", "Quantum Computing", "AI Agents", "Surendra Dodda"],
        visibility=visibility
    )
    return res
