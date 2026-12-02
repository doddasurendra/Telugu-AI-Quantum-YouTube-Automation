"""Delivery & YouTube Publishing API Routes

Built-in 1-click Google OAuth2 connection flow directly on FastAPI (port 8500):
- GET /api/delivery/youtube/connect  -> Redirects to Google OAuth with account picker + login_hint=sdodda073@gmail.com
- GET /api/delivery/youtube/callback -> Exchanges code for permanent YOUTUBE_REFRESH_TOKEN, saves to .env, redirects to Dashboard
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse, HTMLResponse
from typing import Dict, Any, Optional
import html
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

# Least privilege (Part A5 / D1): upload + read channel identity. Captions and
# thumbnails need `youtube.force-ssl`; it will be requested in M6 only if
# those features are enabled. The broad `youtube` scope is no longer requested.
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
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
    client_secret = (env_vals.get("YOUTUBE_CLIENT_SECRET") or settings.YOUTUBE_CLIENT_SECRET.get_secret_value() or "").strip()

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
    # CSRF protection: the state must be one we issued, and is single-use.
    if not state or state not in _oauth_state["valid_states"]:
        return HTMLResponse(status_code=400, content="<h3>Invalid or expired OAuth state. Start again from the dashboard.</h3>")
    _oauth_state["valid_states"].discard(state)
    if error:
        _oauth_state["last_error"] = error
        return HTMLResponse(
            status_code=400,
            content=(
                f"<html><body style='background:#0a0d14;color:#fff;font-family:sans-serif;padding:40px;text-align:center;'>"
                f"<h2 style='color:#ff5252;'>Google Authorization Error: {html.escape(error)}</h2>"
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
    client_secret = (env_vals.get("YOUTUBE_CLIENT_SECRET") or settings.YOUTUBE_CLIENT_SECRET.get_secret_value() or "").strip()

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
        _oauth_state["last_error"] = f"token exchange failed (HTTP {token_resp.status_code})"
        return HTMLResponse(status_code=502, content=(
            "<h2>Token exchange failed</h2><p>HTTP " + str(token_resp.status_code) + ". See server logs.</p>"
            "<p><a href='/'>Back to dashboard</a></p>"))

    tokens = token_resp.json()
    refresh_token = tokens.get("refresh_token")
    access_token = tokens.get("access_token")

    # Part D1: identify the ACTUAL connected channel before trusting the token.
    try:
        ch_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        ch_resp.raise_for_status()
        items = ch_resp.json().get("items", [])
    except Exception as exc:  # noqa: BLE001
        _oauth_state["last_error"] = f"channel lookup failed: {type(exc).__name__}"
        return HTMLResponse(status_code=502, content="<h3>Could not read the connected channel. Token NOT saved.</h3>")

    if not items:
        return HTMLResponse(status_code=400, content="<h3>This Google account has no YouTube channel. Token NOT saved.</h3>")

    ch_id = items[0].get("id", "")
    sn = items[0].get("snippet", {})
    handle = (sn.get("customUrl") or "").strip()
    if handle and not handle.startswith("@"):
        handle = "@" + handle
    expected = settings.EXPECTED_CHANNEL_HANDLE
    if handle.lower() != expected.lower():
        _oauth_state["last_error"] = f"wrong channel: connected {handle or '(no handle)'}, expected {expected}"
        return HTMLResponse(status_code=409, content=(
            f"<h2>Wrong channel - token NOT saved</h2><p>Connected: <b>{html.escape(sn.get('title', ''))}</b> "
            f"({html.escape(handle or 'no handle')}, id {html.escape(ch_id)}).</p>"
            f"<p>Expected: <b>{html.escape(expected)}</b>. Sign in with the Google account that owns that channel "
            f"(choose the Brand Account if prompted), or update EXPECTED_CHANNEL_HANDLE if the handle changed.</p>"
            f"<p><a href='/api/delivery/youtube/connect'>Try again</a></p>"))

    if not refresh_token:
        return HTMLResponse(status_code=400, content=(
            "<h3>Google did not return a refresh token. Revoke the app at myaccount.google.com/permissions "
            "and connect again.</h3>"))

    # Stored in local .env (git-ignored). Move to a secrets manager for any hosted deployment.
    set_key(str(ENV_PATH), "YOUTUBE_REFRESH_TOKEN", refresh_token)
    set_key(str(ENV_PATH), "YOUTUBE_VERIFIED_CHANNEL_ID", ch_id)
    orchestrator.youtube._load_credentials()
    _oauth_state["last_error"] = None
    _oauth_state["connected_channel"] = {"id": ch_id, "title": sn.get("title"), "handle": handle,
                                         "url": f"https://www.youtube.com/channel/{ch_id}"}

    return HTMLResponse(content=(
        f"<h2>YouTube connected and verified</h2><p>{html.escape(sn.get('title', ''))} "
        f"({html.escape(handle)}) - channel id {html.escape(ch_id)}</p><p><a href='/'>Open dashboard</a></p>"))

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
    """Private/unlisted TEST upload of an existing local file (Part A8 / D8).

    Never public. Requires a channel verified against EXPECTED_CHANNEL_HANDLE
    during OAuth. Pre-M1 this used a hardcoded title and fabricated chapter
    timestamps, and allowed any visibility."""
    import re
    project_code = str(payload.get("project_code", ""))
    if not re.fullmatch(r"[A-Za-z0-9_\-]{3,40}", project_code):
        raise HTTPException(status_code=422, detail="project_code must be 3-40 chars [A-Za-z0-9_-]")
    visibility = payload.get("visibility", "private")
    if visibility not in ("private", "unlisted"):
        raise HTTPException(status_code=422, detail="Test uploads may only be private or unlisted.")
    env_vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    if not env_vals.get("YOUTUBE_VERIFIED_CHANNEL_ID"):
        raise HTTPException(status_code=409, detail=(
            f"No channel verified as {settings.EXPECTED_CHANNEL_HANDLE}. Connect via /api/delivery/youtube/connect first."))
    video_path = f"storage/renders/{project_code}.mp4"
    res = await orchestrator.youtube.upload_video(
        video_path=video_path,
        title=str(payload.get("title") or f"[TEST UPLOAD] {project_code}")[:100],
        description="Automated pipeline test upload (private/unlisted). Not for publication.",
        tags=["test"],
        visibility=visibility,
    )
    return res