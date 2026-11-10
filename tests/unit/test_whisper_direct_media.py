"""Unit tests for direct media ingestion and Whisper validation bypass."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from julius.application.use_cases.ingest_and_prepare_audio import (
    IngestAndPrepareAudioUseCase,
    IngestionResult,
)
from julius.domain.models.media import MediaProbeResult
from julius.infrastructure.audio.extractor import AudioExtractor, LoudnessMetrics
from julius.infrastructure.audio.whisper_engine import (
    CorruptedAudioError,
    EmptyAudioError,
    WhisperEngine,
)
from julius.infrastructure.media.downloader import MediaDownloader
from julius.infrastructure.media.probe import MediaProbe


@pytest.mark.asyncio
async def test_whisper_engine_validates_mp4():
    engine = WhisperEngine()
    test_mp4 = Path("temp/test_sample.mp4")
    if not test_mp4.exists():
        pytest.skip("Test sample MP4 not present")
    # Should not raise CorruptedAudioError on .mp4 file
    await engine._validate_audio_file(test_mp4)


@pytest.mark.asyncio
async def test_whisper_engine_validates_media_containers(tmp_path: Path):
    engine = WhisperEngine()
    for ext in [".mp4", ".mkv", ".webm", ".m4a", ".mov", ".flv", ".avi", ".mp3", ".ogg", ".flac", ".aac", ".wav"]:
        media_file = tmp_path / f"test{ext}"
        media_file.write_bytes(b"\x00" * 100)
        # Should not raise CorruptedAudioError for recognized extensions
        await engine._validate_audio_file(media_file)


@pytest.mark.asyncio
async def test_whisper_engine_rejects_corrupted_file(tmp_path: Path):
    engine = WhisperEngine()
    # File smaller than 44 bytes
    too_small = tmp_path / "tiny.mp4"
    too_small.write_bytes(b"short")
    with pytest.raises(CorruptedAudioError):
        await engine._validate_audio_file(too_small)

    # Empty file
    empty_file = tmp_path / "empty.mp4"
    empty_file.write_bytes(b"")
    with pytest.raises(EmptyAudioError):
        await engine._validate_audio_file(empty_file)

    # Unknown extension with unrecognized header
    unrecognized = tmp_path / "test.unknown"
    unrecognized.write_bytes(b"\x00" * 100)
    with pytest.raises(CorruptedAudioError):
        await engine._validate_audio_file(unrecognized)


@pytest.mark.asyncio
async def test_ingest_use_case_bypasses_loudnorm_and_sets_direct_audio_path(tmp_path: Path):
    dummy_source = tmp_path / "video.mp4"
    dummy_source.write_bytes(b"\x00" * 100)

    mock_downloader = MagicMock(spec=MediaDownloader)
    mock_downloader.ingest = AsyncMock(return_value=(dummy_source, "dummy_hash_12345"))

    mock_probe = MagicMock(spec=MediaProbe)
    mock_probe.probe = AsyncMock(
        return_value=MediaProbeResult(
            duration=10.0,
            width=1920,
            height=1080,
            fps=30.0,
            video_codec="h264",
            audio_codec="aac",
            bitrate_kbps=5000,
            has_audio=True,
            channels=2,
            sample_rate=44100,
            container_format="mp4",
        )
    )

    mock_audio_extractor = MagicMock(spec=AudioExtractor)

    use_case = IngestAndPrepareAudioUseCase(
        downloader=mock_downloader,
        probe=mock_probe,
        audio_extractor=mock_audio_extractor,
    )

    result = await use_case.execute(source="https://youtube.com/watch?v=dummy", job_id="test-job-direct")

    assert isinstance(result, IngestionResult)
    assert result.job_id == "test-job-direct"
    # Audio path points directly to media file (bypassing WAV extraction)
    assert result.audio_wav_path == dummy_source
    assert result.source_path == dummy_source

    # Ensure extract_and_normalize and measure_loudness were NEVER called
    mock_audio_extractor.extract_and_normalize.assert_not_called()
    mock_audio_extractor.measure_loudness.assert_not_called()

    # Loudness metrics are default broadcast metrics
    assert isinstance(result.loudness, LoudnessMetrics)
    assert result.loudness.integrated_loudness == -16.0
    assert result.loudness.true_peak == -1.5
    assert result.loudness.loudness_range == 7.0
