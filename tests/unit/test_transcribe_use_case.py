"""Unit tests for TranscribeAudioUseCase application layer.

Enforces TDD: Tests verify use case orchestration, cache lookup on hit,
cache bypass with force_refresh, cache population on miss, and execution metrics.
"""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from julius.application.use_cases.transcribe_audio import (
    TranscribeAudioUseCase,
    TranscriptionResult,
)
from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)


@pytest.fixture
def dummy_transcript() -> TranscriptEntity:
    w = WordTiming(word="Julius", start=0.0, end=0.8, probability=0.99)
    seg = TranscriptSegment(id=0, start=0.0, end=0.8, text="Julius", words=[w])
    return TranscriptEntity(language="en", duration=0.8, segments=[seg], language_probability=0.98)


@pytest.mark.asyncio
async def test_use_case_cache_miss_executes_service_and_caches(
    tmp_path: Path, dummy_transcript: TranscriptEntity
):
    dummy_audio = tmp_path / "audio.wav"
    dummy_audio.write_bytes(b"RIFF" + b"\x00" * 100)

    mock_service = MagicMock()
    mock_service.transcribe = AsyncMock(return_value=dummy_transcript)
    mock_service.actual_device = "cuda"

    mock_cache = MagicMock()
    mock_cache.compute_cache_key.return_value = "cache_key_123"
    mock_cache.get.return_value = None  # Cache miss

    use_case = TranscribeAudioUseCase(
        transcription_service=mock_service,
        cache=mock_cache,
    )

    result = await use_case.execute(
        audio_path=dummy_audio,
        job_id="job-transcribe-001",
        audio_sha256="hash123",
    )

    assert isinstance(result, TranscriptionResult)
    assert result.cached is False
    assert result.job_id == "job-transcribe-001"
    assert result.transcript.full_text == "Julius"
    assert result.detected_language == "en"
    assert result.execution_time_seconds >= 0.0

    mock_service.transcribe.assert_awaited_once_with(dummy_audio, language=None)
    mock_cache.set.assert_called_once_with("cache_key_123", dummy_transcript)


@pytest.mark.asyncio
async def test_use_case_cache_hit_returns_cached_without_transcribing(
    tmp_path: Path, dummy_transcript: TranscriptEntity
):
    dummy_audio = tmp_path / "audio.wav"
    dummy_audio.write_bytes(b"RIFF" + b"\x00" * 100)

    mock_service = MagicMock()
    mock_service.transcribe = AsyncMock()

    mock_cache = MagicMock()
    mock_cache.compute_cache_key.return_value = "cache_key_hit"
    mock_cache.get.return_value = dummy_transcript  # Cache hit

    use_case = TranscribeAudioUseCase(
        transcription_service=mock_service,
        cache=mock_cache,
    )

    result = await use_case.execute(
        audio_path=dummy_audio,
        job_id="job-transcribe-002",
        audio_sha256="hash123",
        force_refresh=False,
    )

    assert result.cached is True
    assert result.transcript.full_text == "Julius"
    mock_service.transcribe.assert_not_awaited()


@pytest.mark.asyncio
async def test_use_case_force_refresh_bypasses_cache(
    tmp_path: Path, dummy_transcript: TranscriptEntity
):
    dummy_audio = tmp_path / "audio.wav"
    dummy_audio.write_bytes(b"RIFF" + b"\x00" * 100)

    mock_service = MagicMock()
    mock_service.transcribe = AsyncMock(return_value=dummy_transcript)
    mock_service.actual_device = "cpu"

    mock_cache = MagicMock()
    mock_cache.compute_cache_key.return_value = "cache_key_force"
    mock_cache.get.return_value = dummy_transcript

    use_case = TranscribeAudioUseCase(
        transcription_service=mock_service,
        cache=mock_cache,
    )

    result = await use_case.execute(
        audio_path=dummy_audio,
        job_id="job-transcribe-003",
        audio_sha256="hash123",
        force_refresh=True,  # Force refresh
    )

    assert result.cached is False
    mock_service.transcribe.assert_awaited_once()
    mock_cache.set.assert_called_once()
