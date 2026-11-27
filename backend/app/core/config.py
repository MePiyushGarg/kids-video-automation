"""Configuration management for the Kids Video Automation System."""
from functools import lru_cache
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    APP_NAME: str = "Kids Video Automation"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"  # development, staging, production

    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    VIDEO_OUTPUT_DIR: Path = DATA_DIR / "videos"
    AUDIO_OUTPUT_DIR: Path = DATA_DIR / "audio"
    VISUAL_OUTPUT_DIR: Path = DATA_DIR / "visuals"
    TEMP_DIR: Path = DATA_DIR / "temp"
    CHARACTER_ASSETS_DIR: Path = BASE_DIR / "character_assets"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/app.db"

    # Redis (optional, for job queue)
    REDIS_URL: Optional[str] = None

    # AI Services
    ELEVENLABS_API_KEY: Optional[str] = None
    ELEVENLABS_VOICE_ID: str = "pNInz6obpgDQGcFmaJgB"  # Adam - warm male voice
    ELEVENLABS_MODEL_ID: str = "eleven_multilingual_v2"

    OPENAI_API_KEY: Optional[str] = None
    OPENAI_TTS_VOICE: str = "onyx"
    OPENAI_TTS_MODEL: str = "tts-1-hd"
    OPENAI_LLM_MODEL: str = "gpt-4o-mini"

    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-3-5-haiku-20241022"

    REPLICATE_API_TOKEN: Optional[str] = None
    REPLICATE_FLUX_MODEL: str = "black-forest-labs/flux-dev"
    REPLICATE_IDEOGRAM_MODEL: str = "ideogram-ai/ideogram-v2"

    # YouTube
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    YOUTUBE_REFRESH_TOKEN: Optional[str] = None
    YOUTUBE_CHANNEL_ID: Optional[str] = None
    YOUTUBE_API_QUOTA_LIMIT: int = 10000

    # Instagram (Meta)
    META_APP_ID: Optional[str] = None
    META_APP_SECRET: Optional[str] = None
    INSTAGRAM_BUSINESS_ACCOUNT_ID: Optional[str] = None
    INSTAGRAM_ACCESS_TOKEN: Optional[str] = None

    # Video Pipeline Config
    VIDEO_RESOLUTION: tuple = (1080, 1920)  # 9:16
    VIDEO_FPS: int = 30
    VIDEO_DURATION_MIN: int = 30
    VIDEO_DURATION_MAX: int = 55
    SCENES_PER_VIDEO: int = 7
    KEN_BURNS_ZOOM_FACTOR: float = 1.15
    BACKGROUND_MUSIC_VOLUME_DB: float = -18.0  # Duck under voiceover
    VOICEOVER_TARGET_LUFS: float = -16.0

    # Character Consistency
    CHARACTER_LOCKED_SEED: int = 42847291
    CHARACTER_IP_ADAPTER_SCALE: float = 0.8
    CONSISTENCY_THRESHOLD_LPIPS: float = 0.15
    CONSISTENCY_THRESHOLD_COLOR_HSV: float = 0.05

    # Scheduling
    TIMEZONE: str = "America/New_York"
    DEFAULT_MORNING_SLOT: str = "08:30"
    DEFAULT_AFTERNOON_SLOT: str = "16:00"
    PEAK_OPTIMIZER_LOOKBACK_DAYS: int = 14
    MIN_DATA_DAYS_FOR_OPTIMIZATION: int = 7
    MAX_SLOT_SHIFT_MINUTES: int = 60
    UPLOAD_BUFFER_MINUTES: int = 15

    # Comment Responder
    COMMENT_FETCH_INTERVAL_HOURS: int = 4
    COMMENT_MAX_REPLY_LENGTH: int = 300
    COMMENT_MODERATION_ENABLED: bool = True
    COMMENT_PROFANITY_LIST: str = "data/profanity_list.txt"

    # SEO
    YOUTUBE_TITLE_MAX_LENGTH: int = 60
    YOUTUBE_TAGS_COUNT: int = 20
    YOUTUBE_HASHTAGS_COUNT: int = 5
    INSTAGRAM_HASHTAGS_COUNT: int = 30

    # Content Safety
    CONTENT_SAFETY_ENABLED: bool = True
    KID_SAFE_TOPICS_ONLY: bool = True

    # Monitoring
    SLACK_WEBHOOK_URL: Optional[str] = None
    GITHUB_ACTIONS_WEBHOOK: Optional[str] = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure directories exist
        for dir_path in [
            self.DATA_DIR,
            self.VIDEO_OUTPUT_DIR,
            self.AUDIO_OUTPUT_DIR,
            self.VISUAL_OUTPUT_DIR,
            self.TEMP_DIR,
        ]:
            dir_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()