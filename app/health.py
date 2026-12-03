"""Honest health report.

Status values:
  OK                    - checked live just now (database, ffmpeg).
  CONFIGURED_NOT_VERIFIED - credentials are present in .env, but no live check
                          exists yet (added in the milestone shown). Never shown as connected.
  NOT_CONNECTED         - credentials missing; ``setup`` says which .env line to fill in.
  ERROR / MISSING       - a live check ran and failed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text

from app.db.migrate import alembic_config
from app.settings import EnvSettings, StudioSettings


def _svc(status: str, detail: str, setup: str = "", milestone: str = "") -> dict[str, str]:
    out = {"status": status, "detail": detail}
    if setup:
        out["setup"] = setup
    if milestone:
        out["live_check_added_in"] = milestone
    return out


def _creds(present: bool, setup: str, milestone: str, what: str) -> dict[str, str]:
    if present:
        return _svc("CONFIGURED_NOT_VERIFIED", f"{what}: credentials found in .env but not tested yet.", milestone=milestone)
    return _svc("NOT_CONNECTED", f"{what}: no credentials.", setup=setup, milestone=milestone)


def _file_set(path: str) -> bool:
    return bool(path) and Path(path).is_file()


def check_database(engine: Engine) -> dict[str, str]:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            current = MigrationContext.configure(conn).get_current_revision()
        head = ScriptDirectory.from_config(alembic_config(str(engine.url))).get_current_head()
        if current != head:
            return _svc("ERROR", f"database schema is at {current}, expected {head}. Restart the app to migrate.")
        return _svc("OK", f"connected, schema revision {current}")
    except Exception as exc:  # noqa: BLE001
        return _svc("ERROR", f"database check failed: {type(exc).__name__}")


def check_binary(name: str) -> dict[str, str]:
    path = shutil.which(name)
    if not path:
        return _svc("MISSING", f"{name} not found on PATH.", setup="Run: winget install Gyan.FFmpeg  then open a new terminal.")
    try:
        out = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=10)
        first = (out.stdout or "").splitlines()[0] if out.stdout else ""
        if out.returncode != 0:
            return _svc("ERROR", f"{name} -version exited with {out.returncode}")
        return _svc("OK", first[:120])
    except Exception as exc:  # noqa: BLE001
        return _svc("ERROR", f"{name} could not run: {type(exc).__name__}")


def build_health(env: EnvSettings, studio: StudioSettings, engine: Engine) -> dict[str, Any]:
    has = lambda s: bool(s.get_secret_value())  # noqa: E731
    services = {
        "database": check_database(engine),
        "ffmpeg": check_binary("ffmpeg"),
        "ffprobe": check_binary("ffprobe"),
        "llm_claude": _creds(has(env.anthropic_api_key), "Fill in ANTHROPIC_API_KEY= in .env", "M2", "Claude API"),
        "search": _creds(
            has(env.tavily_api_key) or has(env.brave_api_key) or has(env.serpapi_api_key),
            "Fill in one of TAVILY_API_KEY= / BRAVE_API_KEY= / SERPAPI_API_KEY= in .env",
            "M2",
            "News/search API",
        ),
        "text_to_speech": _creds(
            has(env.elevenlabs_api_key)
            or _file_set(env.google_tts_credentials_file)
            or (has(env.azure_speech_key) and bool(env.azure_speech_region)),
            "Fill in ELEVENLABS_API_KEY= or GOOGLE_TTS_CREDENTIALS_FILE= or AZURE_SPEECH_KEY= + AZURE_SPEECH_REGION= in .env",
            "M4",
            "Telugu text-to-speech",
        ),
        "email_gmail_smtp": _creds(
            bool(env.smtp_username) and has(env.smtp_app_password) and bool(env.owner_email),
            "Fill in SMTP_USERNAME=, SMTP_APP_PASSWORD= and OWNER_EMAIL= in .env",
            "M2",
            "Gmail SMTP",
        ),
        "youtube": _creds(
            _file_set(env.youtube_client_secrets_file) and _file_set(env.youtube_token_file),
            "Set YOUTUBE_CLIENT_SECRETS_FILE= in .env; the sign-in + channel check flow arrives in M6",
            "M6",
            f"YouTube channel {env.youtube_channel_handle}",
        ),
        "google_drive": _creds(
            _file_set(env.google_drive_credentials_file) and bool(env.google_drive_parent_folder_id),
            "Fill in GOOGLE_DRIVE_CREDENTIALS_FILE= and GOOGLE_DRIVE_PARENT_FOLDER_ID= in .env",
            "M7",
            "Google Drive archive",
        ),
        "notion": _creds(
            has(env.notion_api_key) and bool(env.notion_database_id),
            "Fill in NOTION_API_KEY= and NOTION_DATABASE_ID= in .env",
            "M7",
            "Notion",
        ),
        "git_archive": _creds(
            bool(env.archive_git_repo_path) and (Path(env.archive_git_repo_path) / ".git").is_dir(),
            "Set ARCHIVE_GIT_REPO_PATH= to a local git repo in .env",
            "M7",
            "Git archive of plans and scripts",
        ),
    }
    security = {
        "admin_token": _svc("OK", "set") if env.admin_enabled else _svc(
            "NOT_CONNECTED", "not set: every change is refused", setup="Fill in ADMIN_TOKEN= in .env (24+ characters)"
        ),
        "action_link_signing_key": _svc("OK", "set") if env.action_links_enabled else _svc(
            "NOT_CONNECTED", "not set: email action links are disabled", setup="Fill in APP_SECRET_KEY= in .env (32+ characters)"
        ),
        "bind_host": _svc("OK", f"{env.bind_host} (localhost only)"),
    }
    controls = {
        "kill_switch": "ON - all agents stopped" if studio.kill_switch else "off",
        "public_publishing": "ON" if studio.public_publishing_enabled else "OFF (private/unlisted only)",
        "notifications": "email only",
        "production_mode": studio.production_mode,
        "final_approval_gate": "always required (cannot be turned off)",
    }
    return {"services": services, "security": security, "controls": controls}
