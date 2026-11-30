"""Application Configuration Module

Configurable settings with Asia/Kolkata timezone, API credentials,
scoring weights, budget caps, and operational modes.
"""

from typing import List, Dict
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    APP_NAME: str = "Telugu AI & Quantum YouTube Automation"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    
    # Timezone & Schedule
    TIMEZONE: str = "Asia/Kolkata"
    DAILY_RESEARCH_TIME: str = "07:00"  # 7:00 AM IST
    AUTO_SELECT_DEADLINE_HOURS: int = 4  # Wait 4 hours for human topic selection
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
    
    # YouTube OAuth & API
    YOUTUBE_CLIENT_ID: str = Field(default="", description="Google OAuth Client ID")
    YOUTUBE_CLIENT_SECRET: str = Field(default="", description="Google OAuth Client Secret")
    YOUTUBE_REFRESH_TOKEN: str = Field(default="", description="OAuth Refresh Token")
    DEFAULT_UPLOAD_VISIBILITY: str = "private"  # private, unlisted, public
    
    # Storage & Integrations
    NOTION_API_KEY: str = Field(default="", description="Notion API Token")
    NOTION_DATABASE_ID: str = Field(default="", description="Notion Knowledge Base")
    GOOGLE_DRIVE_FOLDER_ID: str = Field(default="", description="Google Drive Archive Folder")
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./automation.db"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "allow"


settings = Settings()
