"""Typed, validated application configuration.

All values come from environment variables / `.env`. Personal identifiers
(reviewer email, phone numbers) and secrets have EMPTY defaults: nothing
personal or secret is committed to the repository. See `.env.example`.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import List
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ProductionMode(str, Enum):
    FACELESS = "FACELESS"            # Part D2 default: voiceover + visuals
    AVATAR = "AVATAR"                # optional: authorized creator avatar
    SCREEN_RECORDING = "SCREEN_RECORDING"


class Visibility(str, Enum):
    PRIVATE = "private"
    UNLISTED = "unlisted"
    PUBLIC = "public"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App -------------------------------------------------------------
    APP_NAME: str = "Telugu AI & Quantum YouTube Automation"
    APP_VERSION: str = "1.2.0-m1"
    ENVIRONMENT: str = "development"
    APP_BASE_URL: str = "http://localhost:8500"
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True
    CORS_ALLOWED_ORIGINS: List[str] = Field(default_factory=lambda: ["http://localhost:8500", "http://127.0.0.1:8500"])

    # --- Security ----------------------------------------------------------
    # Signs approval/action tokens (HMAC-SHA256). Must be set; >= 32 chars.
    APP_SECRET_KEY: SecretStr = SecretStr("")
    # Required in header `X-Studio-Token` for every state-changing API call.
    STUDIO_ADMIN_TOKEN: SecretStr = SecretStr("")
    ACTION_TOKEN_TTL_HOURS: int = Field(default=48, ge=1, le=168)

    # --- Database ----------------------------------------------------------
    DATABASE_URL: str = "sqlite:///./automation.db"

    # --- Channel (Part D1) -------------------------------------------------
    # Handle the OAuth-connected channel MUST match before any upload.
    EXPECTED_CHANNEL_HANDLE: str = "@SurendraTechVerse"
    YOUTUBE_CLIENT_ID: str = ""
    YOUTUBE_CLIENT_SECRET: SecretStr = SecretStr("")
    YOUTUBE_REFRESH_TOKEN: SecretStr = SecretStr("")
    DEFAULT_UPLOAD_VISIBILITY: Visibility = Visibility.PRIVATE
    # Public publishing stays OFF until a private/unlisted test upload and the
    # approval flow have passed and the owner explicitly enables it (Part C6).
    PUBLIC_PUBLISHING_ENABLED: bool = False

    # --- Human reviewer (Part D4) -----------------------------------------
    REVIEWER_EMAIL: str = ""
    REVIEWER_WHATSAPP_NUMBER: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: SecretStr = SecretStr("")
    WHATSAPP_CLOUD_API_TOKEN: SecretStr = SecretStr("")
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    # Official WhatsApp Business Platform (Cloud API) only - no WhatsApp Web automation.
    WHATSAPP_GRAPH_API_VERSION: str = "v23.0"
    # App secret: verifies X-Hub-Signature-256 on delivery-status webhooks.
    WHATSAPP_APP_SECRET: SecretStr = SecretStr("")
    # Random string you also type into Meta's webhook config (GET handshake).
    WHATSAPP_WEBHOOK_VERIFY_TOKEN: SecretStr = SecretStr("")
    # Approved utility template for review notices. Empty = review notices are
    # NOT sent (business-initiated messages must use an approved template).
    WHATSAPP_REVIEW_TEMPLATE_NAME: str = ""
    WHATSAPP_TEMPLATE_LANGUAGE: str = "en"
    # D4: the review package must be delivered on ALL of these before the
    # project may wait for human approval. Owner decision (2 Dec 2026): email
    # only. Add "WHATSAPP" to re-enable the (already built) WhatsApp sender.
    REVIEW_NOTIFICATION_CHANNELS: List[str] = Field(default_factory=lambda: ["EMAIL"])

    # --- Schedule (Asia/Kolkata, editable) ---------------------------------
    TIMEZONE: str = "Asia/Kolkata"
    DAILY_RESEARCH_TIME: str = "07:00"
    AUTO_SELECT_ENABLED: bool = False
    AUTO_SELECT_DEADLINE_HOURS: int = Field(default=4, ge=1, le=48)

    # --- Approvals (cannot be disabled for final video) --------------------
    MANDATORY_SCRIPT_APPROVAL: bool = True
    MANDATORY_FINAL_APPROVAL: bool = True
    MANDATORY_AVATAR_CALIBRATION: bool = True

    # --- Content -----------------------------------------------------------
    PRODUCTION_MODE: ProductionMode = ProductionMode.FACELESS
    DEFAULT_LONG_DURATION_MINUTES: int = Field(default=8, ge=1, le=60)
    DEFAULT_SHORTS_DURATION_SECONDS: int = Field(default=58, ge=10, le=180)
    DEFAULT_LANGUAGE_AUDIO: str = "te"
    DEFAULT_LANGUAGE_TEXT: str = "en"
    PROJECT_CODE_PREFIX: str = "ASTRA"
    # Sample/mock data may be generated for UI testing. It is always labelled
    # is_mock=True and can never pass a gate that leads to publishing.
    ALLOW_SAMPLE_DATA: bool = True

    # --- Topic scoring weights (must sum to 1.0) ---------------------------
    WEIGHT_RECENCY: float = Field(default=0.25, ge=0, le=1)
    WEIGHT_CREDIBILITY: float = Field(default=0.25, ge=0, le=1)
    WEIGHT_AUDIENCE_RELEVANCE: float = Field(default=0.20, ge=0, le=1)
    WEIGHT_NOVELTY: float = Field(default=0.15, ge=0, le=1)
    WEIGHT_EXPLAINABILITY_TELUGU: float = Field(default=0.10, ge=0, le=1)
    WEIGHT_CHANNEL_FIT: float = Field(default=0.05, ge=0, le=1)

    # --- Budgets ------------------------------------------------------------
    MAX_COST_PER_VIDEO_USD: float = Field(default=12.0, ge=0)
    MONTHLY_BUDGET_USD: float = Field(default=300.0, ge=0)

    # --- Providers (empty = NOT_CONNECTED) ---------------------------------
    ANTHROPIC_API_KEY: SecretStr = SecretStr("")
    GEMINI_API_KEY: SecretStr = SecretStr("")
    OPENAI_API_KEY: SecretStr = SecretStr("")
    SEARCH_API_KEY: SecretStr = SecretStr("")
    SEARCH_PROVIDER: str = ""
    HEYGEN_API_KEY: SecretStr = SecretStr("")
    ELEVENLABS_API_KEY: SecretStr = SecretStr("")
    NOTION_API_KEY: SecretStr = SecretStr("")
    NOTION_DATABASE_ID: str = ""
    GOOGLE_DRIVE_FOLDER_ID: str = ""
    GOOGLE_DRIVE_FOLDER_NAME: str = "YouTube_Telugu_Automation"

    # ----------------------------------------------------------------------
    @field_validator("TIMEZONE")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except ZoneInfoNotFoundError as exc:  # pragma: no cover - message path
            raise ValueError(f"Unknown timezone: {v}") from exc
        return v

    @field_validator("DAILY_RESEARCH_TIME")
    @classmethod
    def _valid_hhmm(cls, v: str) -> str:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            raise ValueError("DAILY_RESEARCH_TIME must be HH:MM (24h)")
        return v

    @field_validator("EXPECTED_CHANNEL_HANDLE")
    @classmethod
    def _valid_handle(cls, v: str) -> str:
        if not v.startswith("@") or len(v) < 2:
            raise ValueError("EXPECTED_CHANNEL_HANDLE must start with '@'")
        return v

    @field_validator("REVIEW_NOTIFICATION_CHANNELS")
    @classmethod
    def _valid_channels(cls, v: List[str]) -> List[str]:
        v = [c.strip().upper() for c in v]
        if not v:
            raise ValueError("REVIEW_NOTIFICATION_CHANNELS cannot be empty (the reviewer must be notified)")
        bad = [c for c in v if c not in ("EMAIL", "WHATSAPP")]
        if bad:
            raise ValueError(f"Unknown review channel(s): {bad}; allowed: EMAIL, WHATSAPP")
        return list(dict.fromkeys(v))

    @field_validator("PROJECT_CODE_PREFIX")
    @classmethod
    def _valid_prefix(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Z][A-Z0-9]{1,9}", v):
            raise ValueError("PROJECT_CODE_PREFIX must be 2-10 uppercase letters/digits")
        return v

    @model_validator(mode="after")
    def _weights_sum_to_one(self) -> "Settings":
        total = sum(self.scoring_weights().values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Topic scoring weights must sum to 1.0 (got {total:.4f})")
        if not self.MANDATORY_FINAL_APPROVAL:
            raise ValueError("MANDATORY_FINAL_APPROVAL cannot be disabled (spec: never publish without final approval)")
        return self

    # ----------------------------------------------------------------------
    def scoring_weights(self) -> dict:
        return {
            "recency": self.WEIGHT_RECENCY,
            "credibility": self.WEIGHT_CREDIBILITY,
            "audience_relevance": self.WEIGHT_AUDIENCE_RELEVANCE,
            "novelty": self.WEIGHT_NOVELTY,
            "explainability_telugu": self.WEIGHT_EXPLAINABILITY_TELUGU,
            "channel_fit": self.WEIGHT_CHANNEL_FIT,
        }

    def secret_values(self) -> List[str]:
        """All non-empty secret values, used by the log redactor."""
        out = []
        for name in type(self).model_fields:
            val = getattr(self, name)
            if isinstance(val, SecretStr) and val.get_secret_value():
                out.append(val.get_secret_value())
        return out


settings = Settings()
