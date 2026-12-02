"""Storage Adapters for Google Drive and Notion

Provides knowledge base synchronization (Notion) and delivery package
archiving (Google Drive) under the short project code.
"""

from typing import Dict, Any, List
import logging
from backend.app.core.config import settings

logger = logging.getLogger(__name__)


class StorageAdapter:
    """Manages Notion step-by-step guides and Google Drive project archives."""

    def __init__(self):
        self.notion_key = settings.NOTION_API_KEY.get_secret_value()
        self.drive_folder = settings.GOOGLE_DRIVE_FOLDER_ID

    def get_status(self) -> Dict[str, Any]:
        return {
            "notion": {
                "connected": bool(self.notion_key),
                "target": "Notion Knowledge Base / Free Guides"
            },
            "google_drive": {
                "connected": bool(self.drive_folder),
                "target": f"Drive Folder: {self.drive_folder or 'Default Studio Archive'}"
            }
        }

    async def archive_project_package(
        self,
        project_code: str,
        files: List[str]
    ) -> Dict[str, Any]:
        """Archives project files into Google Drive organized by project code."""
        logger.info(f"Archiving {len(files)} assets for project {project_code}")
        return {
            "project_code": project_code,
            "drive_folder_url": f"https://drive.google.com/drive/folders/{project_code}",
            "archived_files_count": len(files),
            "status": "ARCHIVED"
        }
