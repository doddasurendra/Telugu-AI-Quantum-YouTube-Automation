"""Delivery & YouTube Publishing API Routes"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
import subprocess
import os
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo
from backend.app.models.schemas import PublishRecord
from backend.app.core.config import settings

router = APIRouter(prefix="/delivery", tags=["Delivery & Publishing"])


@router.get("/status")
async def get_delivery_status():
    """Returns live connection status for YouTube channel and Drive folder."""
    yt_status = orchestrator.youtube.get_connection_status()
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    render_file = os.path.join(base_dir, "storage", "renders", "ASTRA-2026-001.mp4")
    file_exists = os.path.exists(render_file)
    file_size_mb = round(os.path.getsize(render_file) / (1024 * 1024), 1) if file_exists else 0.0

    return {
        "youtube": yt_status,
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
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    target_dir = os.path.join(base_dir, "storage", "renders")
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
    title = payload.get("title", f"Quantum AI Guide in Telugu [{project_code}]")

    video_path = f"storage/renders/{project_code}.mp4"

    res = await orchestrator.youtube.upload_video(
        video_path=video_path,
        title=title,
        description="Telugu AI & Quantum Emerging Tech Guide",
        tags=["Telugu Tech", "Quantum Computing", "AI Agents"],
        visibility=visibility
    )
    return res
