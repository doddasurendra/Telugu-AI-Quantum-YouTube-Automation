"""Settings, Audit Logs & System Health API Routes"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
from backend.app.core.config import settings
from backend.app.core.database import repo
from backend.app.services.orchestrator import orchestrator

router = APIRouter(prefix="/system", tags=["System & Settings"])


@router.get("/status")
async def get_system_status():
    """Returns overview status, current state, active project, and logs."""
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "current_state": orchestrator.state_machine.current_state.value,
        "timezone": settings.TIMEZONE,
        "daily_research_time": settings.DAILY_RESEARCH_TIME,
        "auto_select_enabled": settings.AUTO_SELECT_ENABLED,
        "active_project": orchestrator.active_project,
        "history": orchestrator.state_machine.history
    }


@router.post("/run-today-pipeline")
async def run_today_pipeline():
    """DISABLED. Pre-M1 this endpoint auto-approved every human gate (topic,
    script, avatar calibration with a fabricated 97.2% lip-sync score, final
    video) as 'dashboard:creator' and then uploaded. That bypasses the
    mandatory approvals in Parts A, B and D5, so it has been removed."""
    raise HTTPException(
        status_code=410,
        detail="Disabled: this endpoint bypassed all human approval gates. "
               "Each gate must be approved individually by the authenticated reviewer.",
    )

@router.get("/audit-logs")
async def get_audit_logs():
    return repo._memory_store.get("audit_logs", [])


@router.get("/settings")
async def get_settings():
    return {
        "timezone": settings.TIMEZONE,
        "daily_research_time": settings.DAILY_RESEARCH_TIME,
        "auto_select_deadline_hours": settings.AUTO_SELECT_DEADLINE_HOURS,
        "auto_select_enabled": settings.AUTO_SELECT_ENABLED,
        "mandatory_script_approval": settings.MANDATORY_SCRIPT_APPROVAL,
        "mandatory_avatar_calibration": settings.MANDATORY_AVATAR_CALIBRATION,
        "mandatory_final_approval": settings.MANDATORY_FINAL_APPROVAL,
        "project_code_prefix": settings.PROJECT_CODE_PREFIX,
        "weights": {
            "recency": settings.WEIGHT_RECENCY,
            "credibility": settings.WEIGHT_CREDIBILITY,
            "audience_relevance": settings.WEIGHT_AUDIENCE_RELEVANCE,
            "novelty": settings.WEIGHT_NOVELTY,
            "explainability_telugu": settings.WEIGHT_EXPLAINABILITY_TELUGU,
            "channel_fit": settings.WEIGHT_CHANNEL_FIT
        },
        "max_cost_per_video_usd": settings.MAX_COST_PER_VIDEO_USD,
        "monthly_budget_usd": settings.MONTHLY_BUDGET_USD,
        "default_upload_visibility": settings.DEFAULT_UPLOAD_VISIBILITY.value,
        "public_publishing_enabled": settings.PUBLIC_PUBLISHING_ENABLED,
        "production_mode": settings.PRODUCTION_MODE.value,
        "expected_channel_handle": settings.EXPECTED_CHANNEL_HANDLE
    }
