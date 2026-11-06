"""Unit tests for Julius Centralized Configuration and Structured Logging.

Enforces TDD: Tests verify configuration parsing from environment variables,
sensible defaults, path resolutions, and structured logging initialization.
"""

from pathlib import Path

import pytest

from julius.config.settings import Settings, get_settings
from julius.core.logging import configure_logging, get_logger


class TestSettings:
    def test_default_settings(self):
        settings = Settings()
        assert settings.app_name == "Julius"
        assert settings.environment == "development"
        assert settings.api_port == 8000
        assert settings.api_host == "0.0.0.0"
        assert settings.whisper_model in ("base", "small", "medium", "large-v3")
        assert settings.storage_backend in ("local", "s3")
        assert isinstance(settings.storage_local_dir, Path)
        assert isinstance(settings.temp_dir, Path)

    def test_settings_override_via_env(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("JULIUS_ENVIRONMENT", "production")
        monkeypatch.setenv("JULIUS_API_PORT", "9000")
        monkeypatch.setenv("JULIUS_WHISPER_MODEL", "medium")
        monkeypatch.setenv("JULIUS_HARDWARE_ACCEL", "false")

        settings = Settings()
        assert settings.environment == "production"
        assert settings.api_port == 9000
        assert settings.whisper_model == "medium"
        assert settings.hardware_accel is False

    def test_get_settings_cached_singleton(self):
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_temp_dir_ensured_exists(self, tmp_path: Path):
        test_temp = tmp_path / "custom_temp"
        settings = Settings(temp_dir=test_temp)
        assert settings.temp_dir.exists()


class TestStructuredLogging:
    def test_configure_logging_development(self):
        configure_logging(environment="development", log_level="DEBUG")
        logger = get_logger("test_module")
        assert logger is not None
        # Should not raise exception when logging
        logger.info("Test log event", job_id="job-999", stage="transcription")

    def test_configure_logging_production(self):
        configure_logging(environment="production", log_level="INFO")
        logger = get_logger("test_prod_module")
        assert logger is not None
        logger.info("Production structured log", metric=42)
