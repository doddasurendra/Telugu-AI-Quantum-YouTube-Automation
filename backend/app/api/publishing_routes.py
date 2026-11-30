"""Delivery & YouTube Publishing API Routes"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo
from backend.app.models.schemas import PublishRecord

router = APIRouter(prefix="/delivery", tags=["Delivery & Publishing"])


@router.get("/packages")
async def list_packages():
    pkgs = await repo.list_all("publish_records")
    return pkgs


@router.get("/leads")
async def list_leads():
    leads = await repo.list_all("leads")
    return leads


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
    """Performs private/unlisted safe test upload with YouTube Data API v3 mock/adapter."""
    project_code = payload.get("project_code", "ASTRA-2026-001")
    visibility = payload.get("visibility", "private")

    record = PublishRecord(
        id=f"PUB-{project_code}",
        project_code=project_code,
        platform="YOUTUBE",
        video_render_id=f"RND-{project_code}",
        remote_video_id=f"yt_test_{project_code.lower().replace('-', '_')}",
        url=f"https://youtu.be/test_{project_code.lower()}",
        title=f"Quantum AI Guide in Telugu [{project_code}]",
        visibility=visibility,
        status="UPLOADED_PRIVATE_TEST",
        published_time=None
    )

    await repo.put("publish_records", record.id, record.model_dump())
    await repo.log_audit(
        actor="PUBLISHING_SERVICE",
        action="YOUTUBE_TEST_UPLOAD",
        details={"project_code": project_code, "visibility": visibility}
    )
    return record
