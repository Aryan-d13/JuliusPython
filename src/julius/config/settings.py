"""Centralized Configuration Module for Julius.

Uses pydantic-settings to manage environment-specific variables,
API tokens, storage directories, and GPU model options with validation.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global system configuration settings with environment override support."""

    model_config = SettingsConfigDict(
        env_prefix="JULIUS_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Core Application Info
    app_name: str = Field(default="Julius", description="Application display name")
    app_version: str = Field(default="0.1.0", description="Semantic version string")
    environment: Literal["development", "testing", "production"] = Field(
        default="development", description="Execution runtime environment"
    )
    debug: bool = Field(default=False, description="Enable verbose debug instrumentation")

    # Authentication & Session Security
    jwt_secret_key: str = Field(
        default="julius-development-secret-key-change-in-production-min-32-bytes",
        description="HMAC secret key used for signing session JWT tokens",
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    jwt_access_token_expire_minutes: int = Field(
        default=60 * 24 * 7,
        description="Access token expiration window in minutes (default 7 days)",
    )
    session_cookie_name: str = Field(
        default="julius_session", description="HTTP cookie name for session token"
    )
    session_cookie_secure: bool = Field(
        default=False,
        description="Enforce Secure flag on cookies (must be True in production HTTPS)",
    )
    session_cookie_samesite: Literal["lax", "strict", "none"] = Field(
        default="lax", description="SameSite policy for session cookies"
    )
    google_client_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_google_client_id", "google_client_id"),
        description="Google OAuth 2.0 Web Client ID",
    )
    google_client_secret: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_google_client_secret", "google_client_secret"),
        description="Google OAuth 2.0 Web Client Secret",
    )
    enable_dev_mock_auth: bool = Field(
        default=False,
        validation_alias=AliasChoices("julius_enable_dev_mock_auth", "enable_dev_mock_auth"),
        description="Strictly gated flag for local dev authentication simulation (disabled by default)",
    )

    # API Server Configuration
    api_host: str = Field(default="0.0.0.0", description="FastAPI host bind address")
    api_port: int = Field(default=8000, description="FastAPI listen port")
    api_key_enabled: bool = Field(
        default=False, description="Enforce API key authentication on protected endpoints"
    )
    api_key: str | None = Field(
        default=None, description="Primary API key (will be matched via constant-time comparison)"
    )
    api_keys_hashed: list[str] = Field(
        default_factory=list, description="List of SHA-256 hashes of valid API keys"
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: ["*"], description="CORS allowed origin patterns"
    )
    rate_limit_requests_per_minute: int = Field(
        default=120, ge=1, description="Global rate limit (requests per minute per client)"
    )
    max_upload_size_bytes: int = Field(
        default=500 * 1024 * 1024,
        ge=1024 * 1024,
        description="Maximum accepted multipart upload size in bytes (default 500MB)",
    )
    allowed_upload_extensions: list[str] = Field(
        default_factory=lambda: [".mp4", ".mov", ".mkv", ".webm"],
        description="Whitelisted file extensions for direct video upload",
    )
    allow_private_urls: bool = Field(
        default=False,
        description="Allow downloads from private/internal network addresses (use only for testing)",
    )

    # Metadata & Queue Services
    database_url: str = Field(
        default="sqlite+aiosqlite:///julius.db",
        description="Async SQLAlchemy database connection string",
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis broker connection URI for tasks and leases",
    )

    # Payment Gateway Configuration (Razorpay - Domestic Indian INR & UPI)
    payment_provider_default: Literal["razorpay", "mock"] = Field(
        default="razorpay",
        validation_alias=AliasChoices("julius_payment_provider_default", "payment_provider_default"),
        description="Default payment provider (razorpay or mock)",
    )
    paddle_vendor_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_paddle_vendor_id", "paddle_vendor_id"),
        description="Paddle Merchant/Vendor ID",
    )
    paddle_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_paddle_api_key", "paddle_api_key"),
        description="Paddle API secret key",
    )
    paddle_webhook_secret_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_paddle_webhook_secret_key", "paddle_webhook_secret_key"),
        description="Paddle webhook HMAC verification secret key",
    )
    paddle_sandbox: bool = Field(
        default=True,
        validation_alias=AliasChoices("julius_paddle_sandbox", "paddle_sandbox"),
        description="Whether to use Paddle Sandbox environment",
    )
    razorpay_key_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_razorpay_key_id", "razorpay_key_id"),
        description="Razorpay Key ID",
    )
    razorpay_key_secret: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_razorpay_key_secret", "razorpay_key_secret"),
        description="Razorpay Key Secret",
    )
    razorpay_webhook_secret: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_razorpay_webhook_secret", "razorpay_webhook_secret"),
        description="Razorpay webhook HMAC verification secret",
    )
    welcome_credits: int = Field(
        default=30,
        ge=0,
        validation_alias=AliasChoices("julius_welcome_credits", "welcome_credits"),
        description="Initial free promotional credits awarded to all users on signup",
    )

    # Storage Abstraction
    storage_backend: Literal["local", "s3"] = Field(
        default="local", description="Durable asset storage backend"
    )
    storage_local_dir: Path = Field(
        default=Path("./data/storage"),
        description="Local directory for long-term media storage when storage_backend=local",
    )
    s3_endpoint_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_s3_endpoint_url", "s3_endpoint_url"),
        description="S3 / Cloudflare R2 endpoint URL (e.g. https://<account_id>.r2.cloudflarestorage.com)",
    )
    s3_access_key_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_s3_access_key_id", "s3_access_key_id"),
        description="S3 / Cloudflare R2 Access Key ID",
    )
    s3_secret_access_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_s3_secret_access_key", "s3_secret_access_key"),
        description="S3 / Cloudflare R2 Secret Access Key",
    )
    s3_bucket_name: str = Field(
        default="julius-media",
        validation_alias=AliasChoices("julius_s3_bucket_name", "s3_bucket_name"),
        description="Target S3 / Cloudflare R2 bucket name",
    )
    s3_public_cdn_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_s3_public_cdn_url", "s3_public_cdn_url"),
        description="Public CDN base URL for fast media streaming (e.g. https://cdn.yourdomain.com)",
    )
    s3_region_name: str = Field(
        default="auto",
        validation_alias=AliasChoices("julius_s3_region_name", "s3_region_name"),
        description="S3 region name ('auto' for Cloudflare R2, 'us-east-1' for AWS S3)",
    )
    temp_dir: Path = Field(
        default=Path("./temp"),
        description="Scratch workspace directory for media downloads and renders",
    )

    # Speech-to-Text Model Options
    whisper_model: str = Field(
        default="large-v3-turbo",
        validation_alias=AliasChoices("julius_whisper_model", "whisper_model"),
        description="Whisper model size/identifier (default: large-v3-turbo)",
    )
    whisper_device: str = Field(
        default="auto",
        validation_alias=AliasChoices("julius_whisper_device", "whisper_device"),
        description="Compute device for Whisper (cuda, cpu, auto)",
    )
    whisper_compute_type: str = Field(
        default="auto",
        validation_alias=AliasChoices("julius_whisper_compute_type", "whisper_compute_type"),
        description="Quantization precision (float16, int8, int8_float16, auto)",
    )
    whisper_language: str = Field(
        default="auto",
        validation_alias=AliasChoices("julius_whisper_language", "whisper_language"),
        description="Language ISO code (e.g. 'en', 'hi', or 'auto' for auto-detection)",
    )
    whisper_beam_size: int = Field(
        default=5,
        ge=1,
        le=10,
        validation_alias=AliasChoices("julius_whisper_beam_size", "whisper_beam_size"),
        description="Beam search width for Whisper decoding",
    )
    whisper_vad_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("julius_whisper_vad_enabled", "whisper_vad_enabled"),
        description="Enable Silero Voice Activity Detection filtering",
    )

    # Semantic LLM Options
    llm_provider: Literal["gemini", "groq", "openai", "openrouter", "heuristic"] = Field(
        default="gemini",
        validation_alias=AliasChoices("julius_llm_provider", "llm_provider"),
        description="Default cloud LLM provider for viral analysis",
    )
    gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_gemini_api_key", "gemini_api_key"),
        description="Google Gemini API key",
    )
    groq_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_groq_api_key", "groq_api_key"),
        description="Groq API key",
    )
    openai_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("julius_openai_api_key", "openai_api_key"),
        description="OpenAI API key",
    )
    openrouter_api_key: str | None = Field(
        default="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",
        validation_alias=AliasChoices("julius_openrouter_api_key", "openrouter_api_key"),
        description="OpenRouter API key for LLM analysis fallback",
    )
    gemini_model: str = Field(
        default="gemini-3.5-flash-lite",
        validation_alias=AliasChoices("julius_gemini_model", "gemini_model"),
        description="Gemini model name (default: gemini-3.5-flash-lite)",
    )
    groq_model: str = Field(
        default="qwen/qwen3.8-27b",
        validation_alias=AliasChoices("julius_groq_model", "groq_model"),
        description="Groq model name (default: qwen/qwen3.8-27b)",
    )
    openai_model: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices("julius_openai_model", "openai_model"),
        description="OpenAI model name",
    )
    openrouter_model: str = Field(
        default="baidu/ernie-5.5-flash-preview:free",
        validation_alias=AliasChoices("julius_openrouter_model", "openrouter_model"),
        description="OpenRouter model name (default: baidu/ernie-5.5-flash-preview:free)",
    )

    # Video Ingestion & Hardware Acceleration
    download_max_height: int = Field(
        default=480,
        validation_alias=AliasChoices("julius_download_max_height", "download_max_height"),
        description="Maximum vertical resolution for downloaded source videos (e.g. 480, 720, 1080)",
    )
    hardware_accel: bool = Field(
        default=True,
        description="Enable NVIDIA NVENC hardware video encoding when available",
    )
    ffmpeg_binary: str = Field(default="ffmpeg", description="Path or command name for FFmpeg")
    ffprobe_binary: str = Field(default="ffprobe", description="Path or command name for FFprobe")

    @model_validator(mode="after")
    def ensure_directories_exist(self) -> "Settings":
        """Ensures that configured filesystem directories exist."""
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        (self.temp_dir / "uploads").mkdir(parents=True, exist_ok=True)
        if self.storage_backend == "local":
            self.storage_local_dir.mkdir(parents=True, exist_ok=True)
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Returns the cached singleton Settings instance."""
    return Settings()
