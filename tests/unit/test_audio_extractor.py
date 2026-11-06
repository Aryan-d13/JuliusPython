"""Unit tests for AudioExtractor infrastructure adapter.

Enforces TDD: Tests verify FFmpeg audio extraction, 16kHz mono downmix,
EBU R128 loudness normalization, missing audio stream detection, and error handling.
"""

from pathlib import Path

import pytest

from julius.infrastructure.audio.extractor import (
    AudioExtractionError,
    AudioExtractor,
    LoudnessMetrics,
    NoAudioStreamError,
)


@pytest.mark.asyncio
async def test_extract_and_normalize_valid_video(
    sample_video_path: Path, tmp_path: Path
):
    extractor = AudioExtractor()
    output_wav = tmp_path / "normalized.wav"

    result_path = await extractor.extract_and_normalize(sample_video_path, output_wav)

    assert result_path.exists()
    assert result_path == output_wav
    assert result_path.stat().st_size > 0

    # Verify stream properties with ffprobe
    props = await extractor.verify_audio_properties(result_path)
    assert props["codec_name"] == "pcm_s16le"
    assert props["sample_rate"] == 16000
    assert props["channels"] == 1

    # Measure EBU R128 loudness
    loudness = await extractor.measure_loudness(result_path)
    assert isinstance(loudness, LoudnessMetrics)
    # Expected target: -16 LUFS +/- 1.0 LUFS
    assert loudness.integrated_loudness == pytest.approx(-16.0, abs=1.5)
    # True peak must not exceed -1.5 dBTP
    assert loudness.true_peak <= -1.5


@pytest.mark.asyncio
async def test_extract_video_without_audio_raises_error(
    sample_video_no_audio_path: Path, tmp_path: Path
):
    extractor = AudioExtractor()
    output_wav = tmp_path / "should_fail.wav"

    with pytest.raises(NoAudioStreamError, match="Video contains no audio stream"):
        await extractor.extract_and_normalize(sample_video_no_audio_path, output_wav)


@pytest.mark.asyncio
async def test_extract_nonexistent_file_raises_not_found(tmp_path: Path):
    extractor = AudioExtractor()
    missing_video = tmp_path / "missing.mp4"
    output_wav = tmp_path / "out.wav"

    with pytest.raises(FileNotFoundError, match="Input media file not found"):
        await extractor.extract_and_normalize(missing_video, output_wav)


@pytest.mark.asyncio
async def test_extract_corrupt_file_raises_extraction_error(tmp_path: Path):
    extractor = AudioExtractor()
    corrupt_video = tmp_path / "corrupt.mp4"
    corrupt_video.write_bytes(b"CORRUPTED_NOT_A_VIDEO")
    output_wav = tmp_path / "out.wav"

    with pytest.raises(AudioExtractionError):
        await extractor.extract_and_normalize(corrupt_video, output_wav)
