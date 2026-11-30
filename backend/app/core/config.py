"""Application Configuration Module

Configurable settings with Asia/Kolkata timezone, YouTube channel (@SurendraDodda-r9y),
email delivery (sdodda073@gmail.com), Google Drive archiving, API credentials,
scoring weights, budget caps, and daily production cadence.
"""

from typing import List, Dict
from pydantic_settings import BaseSettings
from pydantic import Field, ConfigDict


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", env_file_encoding="utf-8", extra="allow")

    APP_NAME: str = "Telugu AI & Quantum YouTube Automation"
    APP_VERSION: str = "1.1.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    APP_BASE_URL: str = "http://localhost:8000"
    
    # YouTube Channel Connection
    YOUTUBE_CHANNEL_HANDLE: str = "@SurendraDodda-r9y"
    YOUTUBE_CHANNEL_TITLE: str = "Surendra Dodda (@SurendraDodda-r9y)"
    YOUTUBE_CLIENT_ID: str = Field(default="", description="Google OAuth Client ID")
    YOUTUBE_CLIENT_SECRET: str = Field(default="", description="Google OAuth Client Secret")
    YOUTUBE_REFRESH_TOKEN: str = Field(default="", description="OAuth Refresh Token")
    DEFAULT_UPLOAD_VISIBILITY: str = "private"  # private, unlisted, public
    
    # Email Notifications & Approval Workflow
    NOTIFICATION_EMAIL: str = "sdodda073@gmail.com"
    EMAIL_NOTIFICATIONS_ENABLED: bool = True
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = Field(default="sdodda073@gmail.com", description="SMTP sender / user")
    SMTP_PASSWORD: str = Field(default="", description="Gmail App Password or SMTP secret")
    
    # Google Drive Folder Video Archive
    GOOGLE_DRIVE_FOLDER_NAME: str = "YouTube_Telugu_Automation_SurendraDodda"
    GOOGLE_DRIVE_FOLDER_ID: str = Field(default="", description="Google Drive Archive Folder ID")
    
    # Production Cadence: 1 video per day
    VIDEOS_PER_DAY: int = 1
    DAILY_RESEARCH_TIME: str = "07:00"  # 7:00 AM IST
    TIMEZONE: str = "Asia/Kolkata"
    AUTO_SELECT_DEADLINE_HOURS: int = 4  # Wait 4 hours for email topic selection
    AUTO_SELECT_ENABLED: bool = False   # Safe default: Do NOT auto-select unless enabled
    
    # Mandatory Approvals
    MANDATORY_SCRIPT_APPROVAL: bool = True
    MANDATORY_AVATAR_CALIBRATION: bool = True
    MANDATORY_FINAL_APPROVAL: bool = True
    
    # Content & Formats
    DEFAULT_LONG_DURATION_MINUTES: int = 8
    DEFAULT_SHORTS_DURATION_SECONDS: int = 58
    DEFAULT_ASPECT_RATIO: str = "16:9"
    DEFAULT_LANGUAGE_AUDIO: str = "te"  # Telugu spoken
    DEFAULT_LANGUAGE_TEXT: str = "en"   # English on-screen text
    
    # Project Code
    PROJECT_CODE_PREFIX: str = "ASTRA"
    
    # Scoring Weights (Must sum to 100%)
    WEIGHT_RECENCY: float = 0.25
    WEIGHT_CREDIBILITY: float = 0.25
    WEIGHT_AUDIENCE_RELEVANCE: float = 0.20
    WEIGHT_NOVELTY: float = 0.15
    WEIGHT_EXPLAINABILITY_TELUGU: float = 0.10
    WEIGHT_CHANNEL_FIT: float = 0.05
    
    # Budgets & Limits
    MAX_COST_PER_VIDEO_USD: float = 12.0
    MONTHLY_BUDGET_USD: float = 300.0
    
    # Provider Keys & Endpoints (Optional for Mock/Sandbox Mode)
    ANTHROPIC_API_KEY: str = Field(default="", description="Claude API key")
    GEMINI_API_KEY: str = Field(default="", description="Gemini API key")
    OPENAI_API_KEY: str = Field(default="", description="OpenAI API key")
    HEYGEN_API_KEY: str = Field(default="", description="HeyGen API key")
    ELEVENLABS_API_KEY: str = Field(default="", description="ElevenLabs API key")
    
    # Notion Integration
    NOTION_API_KEY: str = Field(default="", description="Notion API Token")
    NOTION_DATABASE_ID: str = Field(default="", description="Notion Knowledge Base")
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./automation.db"


settings = Settings()
