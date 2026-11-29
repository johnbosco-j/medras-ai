"""
MEDRAS AI Backend - Medical Evidence-driven Document Retrieval and Action Support
Core application configuration and settings.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with sensible keyless defaults."""

    # App
    APP_NAME: str = "MEDRAS AI"
    APP_VERSION: str = "0.2.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database - SQLite default for keyless startup
    DATABASE_URL: str = "sqlite+aiosqlite:///./medras_data/medras.db"

    # File storage
    UPLOAD_DIR: str = "./medras_data/uploads"
    INDEX_DIR: str = "./medras_data/index"
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: str = "pdf,jpg,jpeg,png"

    # Security
    SECRET_KEY: str = "medras-development-only-change-before-use"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    SESSION_TOKEN_TTL_HOURS: int = 24
    TRUSTED_WEB_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    PUBLIC_DEMO: bool = False
    LIVE_PROVIDER_IN_PUBLIC_DEMO: bool = False
    VOICE_REQUESTS_PER_HOUR: int = 20
    DEMO_MODE: bool = True  # Synthetic data only in demo

    # Speech providers (all optional - keyless startup)
    SPEECH_PROVIDER: str = "none"  # none | sarvam | local
    SARVAM_API_KEY: Optional[str] = None
    SARVAM_BASE_URL: str = "https://api.sarvam.ai"
    SARVAM_TTS_MODEL: str = "bulbul:v4-flash"  # bulbul:v4-flash | bulbul:v3
    SARVAM_STT_MODEL: str = "saaras:v4"
    SARVAM_STT_MODE: str = "codemix"  # transcribe | translate | verbatim | translit | codemix
    SARVAM_TTS_SPEAKER_TA: str = "gokul_ta_narration"
    SARVAM_TTS_SPEAKER_EN: str = "simran_en_customer"
    SARVAM_TTS_SPEAKER_HI: str = "kavya_hi_conversational"
    SARVAM_TTS_PACE: float = 1.0  # 0.5 .. 2.0 (preferred 1.0x for gokul_ta_narration)
    SARVAM_TTS_SAMPLE_RATE: int = 22050  # 8000, 16000, 22050, 24000, 32000, 44100, 48000
    SARVAM_TTS_CODEC: str = "mp3"  # mp3 | wav | opus | flac | aac | linear16 | mulaw | alaw
    SARVAM_PRONUNCIATION_DICT_ID: Optional[str] = None
    LOCAL_SPEECH_ENABLED: bool = False

    # LLM providers (all optional)
    LLM_PROVIDER: str = "none"  # none | openai | google | local
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    GOOGLE_API_KEY: Optional[str] = None
    GOOGLE_MODEL: str = "gemini-2.5-flash"
    LOCAL_LLM_ENABLED: bool = False
    LOCAL_LLM_MODEL: str = ""

    # Google Calendar (optional)
    GOOGLE_CALENDAR_CLIENT_ID: Optional[str] = None
    GOOGLE_CALENDAR_CLIENT_SECRET: Optional[str] = None
    GOOGLE_CALENDAR_REDIRECT_URI: str = "http://localhost:3000/auth/google/callback"

    # Tesseract OCR & optional MEDRAS Vision provider
    TESSERACT_CMD: str = "tesseract"
    TESSERACT_LANG: str = "eng+tam"
    MEDRAS_VISION_ENABLED: bool = True

    # Retrieval
    RETRIEVAL_TOP_K: int = 5
    MIN_CONFIDENCE_THRESHOLD: float = 0.6

    # Timezone
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


@lru_cache()
def get_settings() -> Settings:
    return Settings()


def ensure_directories() -> None:
    """Create required data directories."""
    settings = get_settings()
    dirs = [settings.UPLOAD_DIR, settings.INDEX_DIR]
    if settings.DATABASE_URL.startswith("sqlite"):
        raw_path = settings.DATABASE_URL.split("///", 1)[-1]
        if raw_path and raw_path != ":memory:":
            dirs.append(str(Path(raw_path).parent))
    for dir_path in dirs:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
