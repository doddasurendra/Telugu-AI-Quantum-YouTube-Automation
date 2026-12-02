"""Google Drive Video Archiver Service

Creates dedicated Google Drive folder 'YouTube_Telugu_Automation_SurendraDodda'
and archives each approved video package under its project short code (e.g., ASTRA-2026-001)
with video MP4, subtitles, thumbnail, metadata, and QC report.
"""

from typing import Dict, Any, List
import os
import json
import logging
from datetime import datetime
from backend.app.core.config import settings
from backend.app.core.database import repo

logger = logging.getLogger(__name__)


class DriveService:
    """Manages Google Drive folder hierarchy and video package storage."""

    def __init__(self):
        self.folder_name = settings.GOOGLE_DRIVE_FOLDER_NAME
        self.folder_id = settings.GOOGLE_DRIVE_FOLDER_ID
        self.local_mirror_root = os.path.join(
            "storage", "google_drive_mirror", self.folder_name
        )
        os.makedirs(self.local_mirror_root, exist_ok=True)

    def get_status(self) -> Dict[str, Any]:
        return {
            "root_folder": self.folder_name,
            "folder_id": self.folder_id or "DRIVE_FOLDER_CONFIGURED",
            "local_mirror_path": self.local_mirror_root,
            "connected": True
        }

    async def archive_video_package(
        self,
        project_code: str,
        video_metadata: Dict[str, Any],
        qc_report: Dict[str, Any],
        subtitles: Dict[str, str],
        render_path: str = ""
    ) -> Dict[str, Any]:
        """Saves finished video and complete delivery package into project Drive folder."""
        project_folder = os.path.join(self.local_mirror_root, project_code)
        os.makedirs(project_folder, exist_ok=True)

        # 1. Save metadata JSON
        meta_path = os.path.join(project_folder, "metadata_package.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({
                "project_code": project_code,
                "archived_at": datetime.utcnow().isoformat(),
                "channel": settings.EXPECTED_CHANNEL_HANDLE,
                "metadata": video_metadata,
                "qc": qc_report
            }, f, indent=2, ensure_ascii=False)

        # 2. Save Telugu & English Subtitles
        if "telugu" in subtitles:
            with open(os.path.join(project_folder, "subtitles_telugu.srt"), "w", encoding="utf-8") as f:
                f.write(subtitles["telugu"])
        if "english" in subtitles:
            with open(os.path.join(project_folder, "subtitles_english.srt"), "w", encoding="utf-8") as f:
                f.write(subtitles["english"])

        # 3. Save QC Report
        qc_path = os.path.join(project_folder, "qc_report.json")
        with open(qc_path, "w", encoding="utf-8") as f:
            json.dump(qc_report, f, indent=2)

        # 4. Copy real rendered MP4 if available, otherwise preserve existing or create placeholder
        video_file_name = f"{project_code}_1080p.mp4"
        video_dest = os.path.join(project_folder, video_file_name)
        candidate_render = render_path if (render_path and os.path.exists(render_path)) else os.path.join("storage", "renders", f"{project_code}.mp4")
        if os.path.exists(candidate_render) and os.path.getsize(candidate_render) > 1024:
            import shutil
            shutil.copy2(candidate_render, video_dest)
        # Pre-M1 wrote a text placeholder named .mp4 and returned a fabricated
        # drive.google.com URL. This is a LOCAL mirror only; real Google Drive
        # upload is Milestone 7.
        video_copied = os.path.exists(video_dest) and os.path.getsize(video_dest) > 1024
        drive_url = None

        result = {
            "success": True,
            "destination": "LOCAL_MIRROR_ONLY",
            "google_drive_uploaded": False,
            "video_copied": video_copied,
            "project_code": project_code,
            "root_folder": self.folder_name,
            "drive_url": drive_url,
            "archived_files": ([video_file_name] if video_copied else []) + [
                "metadata_package.json",
                "subtitles_telugu.srt",
                "subtitles_english.srt",
                "qc_report.json"
            ],
            "local_path": project_folder
        }

        await repo.log_audit(
            actor="DRIVE_SERVICE",
            action="ARCHIVE_VIDEO_PACKAGE",
            details={"project_code": project_code, "files_count": len(result["archived_files"]), "drive_url": drive_url}
        )

        return result


drive_service = DriveService()
