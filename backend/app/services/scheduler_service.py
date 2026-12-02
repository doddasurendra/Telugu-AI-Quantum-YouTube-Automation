"""Daily Production Scheduler Service

Enforces a 1-video-per-day production cadence for channel the expected channel:
1. Runs daily morning scout at 07:00 AM IST.
2. Dispatches 3 candidate topics to the configured reviewer email.
3. Upon email topic selection: Deep research & Telugu script drafting.
4. Renders talking head + 34 visual parts Remotion/FFmpeg factory video.
5. Runs automated QC (loudness, lip-sync, assertions).
6. Dispatches final review email to the configured reviewer email with 1-click approval.
7. Upon approval: Uploads to YouTube the expected channel and archives in Google Drive.
"""

from typing import Dict, Any, Optional
import asyncio
from datetime import datetime, timezone
import logging
from backend.app.core.config import settings
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo

logger = logging.getLogger(__name__)


class DailySchedulerService:
    """Manages the daily recurring production loop."""

    def __init__(self):
        self.timezone = settings.TIMEZONE
        self.daily_time = settings.DAILY_RESEARCH_TIME
        self.videos_per_day = 1
        self.channel_handle = settings.EXPECTED_CHANNEL_HANDLE
        self.notification_email = settings.REVIEWER_EMAIL
        self.is_running = False

    def get_schedule_status(self) -> Dict[str, Any]:
        return {
            "schedule": f"Every 1 day at {self.daily_time} {self.timezone}",
            "cadence": f"{self.videos_per_day} Video per day",
            "target_channel": self.channel_handle,
            "target_email": self.notification_email,
            "drive_archive": settings.GOOGLE_DRIVE_FOLDER_NAME,
            "is_active": True,
            "next_run": f"Tomorrow at {self.daily_time} ({self.timezone})"
        }

    async def execute_morning_cycle(self) -> Dict[str, Any]:
        """Executes the daily morning run: scouts topics and emails the configured reviewer email."""
        logger.info(f"Starting daily production cycle for {self.channel_handle}")
        
        # 1. Scout 3 topics & email to the configured reviewer email
        scout_res = await orchestrator.run_stage_0_scout()
        
        await repo.log_audit(
            actor="SCHEDULER_SERVICE",
            action="DAILY_CYCLE_STARTED",
            details={
                "channel": self.channel_handle,
                "email": self.notification_email,
                "topics_generated": len(scout_res.get("topics", []))
            }
        )

        return {
            "status": "MORNING_CYCLE_COMPLETE",
            "message": f"3 candidate topics generated and emailed to {self.notification_email}",
            "data": scout_res
        }


scheduler_service = DailySchedulerService()
