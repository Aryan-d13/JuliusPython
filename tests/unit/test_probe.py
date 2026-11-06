"""Unit tests for MediaProbe infrastructure adapter.

Enforces TDD: Tests verify ffprobe subprocess execution, JSON parsing,
stream extraction, missing audio detection, and error/timeout handling.
"""

from pathlib import Path

import pytest

from julius.domain.models.media import MediaProbeResult
from julius.infrastructure.media.probe import MediaProbe


@pytest.mark.asyncio
async def test_probe_media_landscape_file(sample_video_path: Path):
    probe_service = MediaProbe()
    result = await probe_service.probe(sample_video_path)

    assert isinstance(result, MediaProbeResult)
    assert result.duration == pytest.approx(2.0, 0.1)
    assert result.width == 1280
    assert result.height == 720
    assert result.fps == pytest.approx(30.0, 0.1)
    assert result.avg_fps == pytest.approx(30.0, 0.1)
    assert result.video_codec in ("h264", "libx264")
    assert result.pixel_format == "yuv420p"
    assert result.container_format is not None
    assert result.file_size is not None and result.file_size > 0
    assert result.audio_codec == "aac"
    assert result.audio_sample_rate == 44100
    assert result.has_audio is True
    assert result.is_vertical is False
    assert result.aspect_ratio == pytest.approx(16 / 9, 0.05)


@pytest.mark.asyncio
async def test_probe_media_vertical_file(sample_vertical_video_path: Path):
    probe_service = MediaProbe()
    result = await probe_service.probe(sample_vertical_video_path)

    assert isinstance(result, MediaProbeResult)
    assert result.width == 720
    assert result.height == 1280
    assert result.is_vertical is True
    assert result.aspect_ratio == pytest.approx(9 / 16, 0.05)


@pytest.mark.asyncio
async def test_probe_video_without_audio_stream(sample_video_no_audio_path: Path):
    probe_service = MediaProbe()
    result = await probe_service.probe(sample_video_no_audio_path)

    assert isinstance(result, MediaProbeResult)
    assert result.has_audio is False
    assert result.audio_codec is None
    assert result.audio_sample_rate is None
    assert result.audio_channels is None


@pytest.mark.asyncio
async def test_probe_nonexistent_file_raises_not_found(tmp_path: Path):
    probe_service = MediaProbe()
    missing_file = tmp_path / "does_not_exist.mp4"
    with pytest.raises(FileNotFoundError, match="File not found"):
        await probe_service.probe(missing_file)


@pytest.mark.asyncio
async def test_probe_corrupt_file_raises_runtime_error(tmp_path: Path):
    probe_service = MediaProbe()
    corrupt_file = tmp_path / "corrupt.mp4"
    corrupt_file.write_text("NOT A REAL MP4 CONTAINER", encoding="utf-8")
    with pytest.raises(RuntimeError, match="ffprobe failed"):
        await probe_service.probe(corrupt_file)


@pytest.mark.asyncio
async def test_probe_timeout_raises_timeout_error(sample_video_path: Path):
    # Set an impossible timeout of 0.0001 seconds
    probe_service = MediaProbe(timeout_seconds=0.0001)
    with pytest.raises(TimeoutError, match="ffprobe timed out"):
        await probe_service.probe(sample_video_path)
