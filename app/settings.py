"""Two kinds of settings.

* ``EnvSettings``   - secrets and infrastructure, read from ``.env`` (git-ignored).
                      Never stored in the database, never returned by the API.
* ``StudioSettings`` - owner-editable behaviour (schedule, weights, budgets, kill
                      switch...). Stored in the database, validated on every save.

``StudioSettings`` uses ``extra="forbid"`` on purpose: there is no field that
can turn off Gate 3 (final approval), turn off Gate 2, auto-approve a script or
video, or add WhatsApp. Any payload that tries is rejected, not ignored.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MIN_SECRET_KEY_LEN = 32
MIN_ADMIN_TOKEN_LEN = 24


class EnvSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- core -------------------------------------------------------------
    database_url: str = "sqlite:///./data/studio.db"
    data_dir: Path = Path("data")
    bind_host: str = "127.0.0.1"
    port: int = 8000
    public_base_url: str = "http://127.0.0.1:8000"
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
    log_level: str = "INFO"
    log_json: bool = True

    # --- security -----------------------------------------------------------
    app_secret_key: SecretStr = SecretStr("")  # signs email action links
    admin_token: SecretStr = SecretStr("")  # required header for every change
    action_link_ttl_hours: int = Field(default=48, ge=1, le=168)

    # --- channel & owner ------------------------------------------------------
    youtube_channel_handle: str = "@SurendraTechVerse"
    owner_email: str = ""

    # --- LLM / search / voice -------------------------------------------------
    anthropic_api_key: SecretStr = SecretStr("")
    tavily_api_key: SecretStr = SecretStr("")
    brave_api_key: SecretStr = SecretStr("")
    serpapi_api_key: SecretStr = SecretStr("")
    elevenlabs_api_key: SecretStr = SecretStr("")
    google_tts_credentials_file: str = ""
    azure_speech_key: SecretStr = SecretStr("")
    azure_speech_region: str = ""

    # --- email (Gmail SMTP + App Password) --------------------------------------
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_app_password: SecretStr = SecretStr("")

    # --- YouTube / Google / archive ---------------------------------------------
    youtube_client_secrets_file: str = ""
    youtube_token_file: str = "secrets/youtube_token.json"
    google_drive_credentials_file: str = ""
    google_drive_parent_folder_id: str = ""
    notion_api_key: SecretStr = SecretStr("")
    notion_database_id: str = ""
    archive_git_repo_path: str = ""

    @field_validator("bind_host")
    @classmethod
    def _loopback_only(cls, v: str) -> str:
        if v not in LOOPBACK_HOSTS:
            raise ValueError("BIND_HOST must be 127.0.0.1, localhost or ::1 (dashboard and API run on localhost only)")
        return v

    @field_validator("youtube_channel_handle")
    @classmethod
    def _handle(cls, v: str) -> str:
        if not re.fullmatch(r"@[A-Za-z0-9._-]{3,30}", v):
            raise ValueError("YOUTUBE_CHANNEL_HANDLE must look like @SurendraTechVerse")
        return v

    @field_validator("owner_email")
    @classmethod
    def _email(cls, v: str) -> str:
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("OWNER_EMAIL is not a valid email address")
        return v

    # helpers ---------------------------------------------------------------
    @property
    def action_links_enabled(self) -> bool:
        return len(self.app_secret_key.get_secret_value()) >= MIN_SECRET_KEY_LEN

    @property
    def admin_enabled(self) -> bool:
        return len(self.admin_token.get_secret_value()) >= MIN_ADMIN_TOKEN_LEN

    def secret_values(self) -> list[str]:
        """Every secret value currently set; used by the log redactor."""
        out = []
        for name in type(self).model_fields:
            val = getattr(self, name)
            if isinstance(val, SecretStr) and val.get_secret_value():
                out.append(val.get_secret_value())
        return out


@lru_cache
def get_env_settings() -> EnvSettings:
    return EnvSettings()


# ---------------------------------------------------------------------------
# Owner-editable settings (stored in DB)
# ---------------------------------------------------------------------------


class ScoringWeights(BaseModel):
    """Topic score weights in percent. Must add up to exactly 100."""

    model_config = ConfigDict(extra="forbid")

    recency: int = Field(25, ge=0, le=100)
    source_credibility: int = Field(25, ge=0, le=100)
    audience_relevance: int = Field(20, ge=0, le=100)
    novelty: int = Field(15, ge=0, le=100)
    telugu_explainability: int = Field(10, ge=0, le=100)
    channel_fit: int = Field(5, ge=0, le=100)

    @model_validator(mode="after")
    def _sum_100(self) -> "ScoringWeights":
        total = sum(self.model_dump().values())
        if total != 100:
            raise ValueError(f"scoring weights must add up to 100 (they add up to {total})")
        return self


class StudioSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    daily_research_time: str = "07:00"
    timezone: str = "Asia/Kolkata"
    topics_per_day: Literal[3] = 3
    # Owner decision 2026-12-03: email only. There is deliberately no other value.
    notification_channel: Literal["email"] = "email"
    # Avatar mode needs a stored written-consent record; that arrives in M4.
    production_mode: Literal["faceless"] = "faceless"
    default_upload_privacy: Literal["private", "unlisted"] = "private"
    public_publishing_enabled: bool = False
    # Auto-select exists ONLY for the topic step (Gate 1). Gates 2 and 3 have no
    # auto option at all.
    auto_select_topic_enabled: bool = False
    auto_select_deadline_hours: int = Field(6, ge=1, le=72)
    scoring_weights: ScoringWeights = Field(default_factory=ScoringWeights)
    max_cost_per_video_usd: float = Field(5.0, gt=0, le=1000)
    daily_budget_usd: float = Field(10.0, gt=0, le=10000)
    monthly_budget_usd: float = Field(100.0, gt=0, le=100000)
    max_agent_retries: int = Field(2, ge=0, le=5)
    kill_switch: bool = False

    @field_validator("daily_research_time")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        m = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", v)
        if not m:
            raise ValueError("daily_research_time must be HH:MM in 24-hour time, e.g. 07:00")
        return v

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown timezone {v!r}") from exc
        return v

    @model_validator(mode="after")
    def _budgets_consistent(self) -> "StudioSettings":
        if self.max_cost_per_video_usd > self.daily_budget_usd:
            raise ValueError("max_cost_per_video_usd cannot be larger than daily_budget_usd")
        if self.daily_budget_usd > self.monthly_budget_usd:
            raise ValueError("daily_budget_usd cannot be larger than monthly_budget_usd")
        return self
