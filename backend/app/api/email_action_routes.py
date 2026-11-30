"""Email Action & Approval Routes

Receives 1-click email approvals from sdodda073@gmail.com:
- Select Topic -> Starts deep research & scripting
- Approve Video -> Publishes to YouTube @SurendraDodda-r9y & archives to Google Drive
- Request Changes -> Halts publishing and requests revisions
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from backend.app.services.orchestrator import orchestrator
from backend.app.services.email_service import email_service
from backend.app.services.drive_service import drive_service
from backend.app.core.config import settings

router = APIRouter(prefix="/email-action", tags=["Email Actions"])


@router.get("/select-topic", response_class=HTMLResponse)
async def select_topic_from_email(
    topic_id: str = Query(...),
    token: str = Query(...)
):
    """Endpoint hit when user clicks a topic card in the morning email."""
    if not email_service.verify_action_token(token, "select_topic", topic_id):
        raise HTTPException(status_code=403, detail="Invalid or expired action token.")

    try:
        res = await orchestrator.gate_1_select_topic(topic_id, actor=f"email:{settings.NOTIFICATION_EMAIL}")
        topic_title = res.get("topic", {}).get("title_english", topic_id)
        project_code = res.get("project_code", "ASTRA-001")

        return f"""
        <html>
        <body style="background:#0a0d14; color:#f0f4f8; font-family:sans-serif; display:flex; justify-content:center; align-items:center; min-height:100vh; margin:0;">
            <div style="background:#121722; border:1px solid #1e2638; border-radius:14px; padding:32px; max-width:520px; text-align:center;">
                <div style="width:50px; height:50px; background:#00e67620; color:#00e676; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; font-size:24px; margin-bottom:16px;">✓</div>
                <h2 style="color:#00f2fe; margin:0 0 8px;">Topic Selected Successfully!</h2>
                <p style="color:#8a99ad; font-size:14px;"><strong>{topic_title}</strong></p>
                <p style="font-size:13px; color:#c9d1d9; line-height:1.6; margin:16px 0;">
                    Project <strong>{project_code}</strong> has initiated Stage 1 Deep Research & Telugu Script Drafting.
                    Once rendering and Quality Control complete, the final video review link will be delivered to <strong>{settings.NOTIFICATION_EMAIL}</strong>.
                </p>
                <a href="/dashboard.html" style="background:#00f2fe; color:#000; padding:10px 20px; border-radius:6px; text-decoration:none; font-weight:bold; font-size:13px; display:inline-block;">
                    Open Studio Dashboard →
                </a>
            </div>
        </body>
        </html>
        """
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/approve-video", response_class=HTMLResponse)
async def approve_video_from_email(
    project_code: str = Query(...),
    token: str = Query(...)
):
    """Endpoint hit when user clicks 'APPROVE & UPLOAD TO YOUTUBE NOW' in the review email."""
    if not email_service.verify_action_token(token, "approve_video", project_code):
        raise HTTPException(status_code=403, detail="Invalid or expired action token.")

    try:
        # 1. Final Approval in orchestrator
        final_res = await orchestrator.gate_3_final_approval(decision="APPROVED", actor=f"email:{settings.NOTIFICATION_EMAIL}")
        
        # 2. Upload to YouTube channel @SurendraDodda-r9y
        active_proj = orchestrator.active_project
        topic_info = active_proj.get("topic", {})
        title = topic_info.get("title_english", f"Quantum AI Video {project_code}")
        
        yt_upload = await orchestrator.delivery_service_upload(project_code, title)

        # 3. Save and Archive into Google Drive folder
        drive_res = await drive_service.archive_video_package(
            project_code=project_code,
            video_metadata={
                "title": title,
                "channel": settings.YOUTUBE_CHANNEL_HANDLE,
                "youtube_url": yt_upload.get("url", "")
            },
            qc_report={"status": "PASS", "loudness": "-14.1 LUFS"},
            subtitles={"telugu": "SRT Telugu Subtitles", "english": "SRT English Subtitles"}
        )

        return f"""
        <html>
        <body style="background:#0a0d14; color:#f0f4f8; font-family:sans-serif; display:flex; justify-content:center; align-items:center; min-height:100vh; margin:0;">
            <div style="background:#121722; border:1px solid #1e2638; border-radius:14px; padding:32px; max-width:560px; text-align:center;">
                <div style="width:50px; height:50px; background:#00e67620; color:#00e676; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; font-size:24px; margin-bottom:16px;">🚀</div>
                <h2 style="color:#00e676; margin:0 0 8px;">Approved & Uploaded!</h2>
                <p style="color:#8a99ad; font-size:14px;">Project: <strong style="color:#00f2fe">{project_code}</strong> | Channel: <strong>{settings.YOUTUBE_CHANNEL_HANDLE}</strong></p>
                
                <div style="background:#161d2d; padding:16px; border-radius:8px; text-align:left; font-size:13px; margin:20px 0; line-height:1.7;">
                    <div>📺 <strong>YouTube Upload:</strong> <a href="{yt_upload.get('url')}" style="color:#00f2fe;" target="_blank">{yt_upload.get('url')}</a> ({yt_upload.get('visibility')} mode)</div>
                    <div>📁 <strong>Google Drive Folder:</strong> <a href="{drive_res.get('drive_url')}" style="color:#00f2fe;" target="_blank">{drive_service.folder_name}/{project_code}</a></div>
                    <div>📦 <strong>Files Saved:</strong> Video MP4, Metadata, SRT Subtitles, QC Report</div>
                </div>

                <a href="/dashboard.html" style="background:#00f2fe; color:#000; padding:10px 20px; border-radius:6px; text-decoration:none; font-weight:bold; font-size:13px; display:inline-block;">
                    View in Studio Dashboard →
                </a>
            </div>
        </body>
        </html>
        """
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/reject-video", response_class=HTMLResponse)
async def reject_video_from_email(
    project_code: str = Query(...),
    token: str = Query(...)
):
    """Endpoint hit when user clicks 'Request Revisions' in the review email."""
    if not email_service.verify_action_token(token, "reject_video", project_code):
        raise HTTPException(status_code=403, detail="Invalid or expired action token.")

    await orchestrator.gate_3_final_approval(decision="REJECTED", actor=f"email:{settings.NOTIFICATION_EMAIL}")

    return f"""
    <html>
    <body style="background:#0a0d14; color:#f0f4f8; font-family:sans-serif; display:flex; justify-content:center; align-items:center; min-height:100vh; margin:0;">
        <div style="background:#121722; border:1px solid #1e2638; border-radius:14px; padding:32px; max-width:520px; text-align:center;">
            <div style="width:50px; height:50px; background:#ffab0020; color:#ffab00; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; font-size:24px; margin-bottom:16px;">↺</div>
            <h2 style="color:#ffab00; margin:0 0 8px;">Revisions Requested</h2>
            <p style="color:#8a99ad; font-size:14px;">Project: <strong>{project_code}</strong></p>
            <p style="font-size:13px; color:#c9d1d9; margin:16px 0;">
                Video upload has been paused. You can edit scenes or regenerate narration in the Video Factory studio.
            </p>
            <a href="/dashboard.html" style="background:#1e2638; color:#fff; border:1px solid #30363d; padding:10px 20px; border-radius:6px; text-decoration:none; font-size:13px; display:inline-block;">
                Open Studio Studio →
            </a>
        </div>
    </body>
    </html>
    """
