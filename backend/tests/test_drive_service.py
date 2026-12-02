"""Unit tests for Google Drive Archiver Service"""

import pytest
import os
import json
from backend.app.services.drive_service import drive_service
from backend.app.core.config import settings


@pytest.mark.asyncio
async def test_drive_archive_package():
    project_code = "ASTRA-TEST-DRIVE-01"
    meta = {
        "title": "Quantum Computing Telugu Guide",
        "channel": settings.EXPECTED_CHANNEL_HANDLE
    }
    qc = {"status": "BLOCKED", "details": "test fixture"}
    subtitles = {
        "telugu": "1\n00:00:00,000 --> 00:00:02,000\nక్వాంటమ్ టెస్ట్\n",
        "english": "1\n00:00:00,000 --> 00:00:02,000\nQuantum Test\n"
    }

    res = await drive_service.archive_video_package(
        project_code=project_code,
        video_metadata=meta,
        qc_report=qc,
        subtitles=subtitles
    )

    assert res["success"] is True
    assert res["project_code"] == project_code
    assert res["root_folder"] == settings.GOOGLE_DRIVE_FOLDER_NAME
    # Honest: local mirror only, no fabricated Drive URL, no fake .mp4 placeholder
    assert res["destination"] == "LOCAL_MIRROR_ONLY"
    assert res["google_drive_uploaded"] is False and res["drive_url"] is None
    assert res["video_copied"] is False
    assert len(res["archived_files"]) == 4

    # Check local mirror on disk
    local_dir = res["local_path"]
    assert os.path.exists(local_dir)
    assert os.path.exists(os.path.join(local_dir, "metadata_package.json"))
    assert os.path.exists(os.path.join(local_dir, "subtitles_telugu.srt"))
    assert os.path.exists(os.path.join(local_dir, "qc_report.json"))
