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

    # API Server Configuration
    api_host: str = Field(default="0.0.0.0", description="FastAPI host bind address")
    api_port: int = Field(default=8000, description="FastAPI listen port")

    # Metadata & Queue Services
    database_url: str = Field(
        default="sqlite+aiosqlite:///julius.db",
        description="Async SQLAlchemy database connection string",
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis broker connection URI for tasks and leases",
    )

    # Storage Abstraction
    storage_backend: Literal["local", "s3"] = Field(
        default="local", description="Durable asset storage backend"
    )
    storage_local_dir: Path = Field(
        default=Path("./data/storage"),
        description="Local directory for long-term media storage when storage_backend=local",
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
    llm_provider: Literal["gemini", "openai"] = Field(
        default="gemini", description="Default cloud LLM provider for viral analysis"
    )
    gemini_api_key: str | None = Field(default=None, description="Google Gemini API key")
    openai_api_key: str | None = Field(default=None, description="OpenAI API key")
    gemini_model: str = Field(default="gemini-2.0-flash", description="Gemini model name")
    openai_model: str = Field(default="gpt-4o-mini", description="OpenAI model name")

    # Video & Hardware Acceleration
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
        if self.storage_backend == "local":
            self.storage_local_dir.mkdir(parents=True, exist_ok=True)
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Returns the cached singleton Settings instance."""
    return Settings()
