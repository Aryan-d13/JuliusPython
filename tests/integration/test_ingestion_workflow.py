"""Integration test for the complete Phase 2 Media Ingestion & Audio Preprocessing workflow.

Tests the end-to-end pipeline:
Source input -> Download/Ingest -> MediaProbe -> Audio Extraction -> Normalized 16kHz WAV.
"""

from pathlib import Path

import pytest

from julius.application.use_cases.ingest_and_prepare_audio import (
    IngestAndPrepareAudioUseCase,
    IngestionResult,
)
from julius.infrastructure.audio.extractor import AudioExtractor
from julius.infrastructure.media.downloader import MediaDownloader
from julius.infrastructure.media.probe import MediaProbe


@pytest.mark.asyncio
async def test_end_to_end_ingestion_and_audio_preparation(
    sample_video_path: Path, tmp_path: Path
):
    scratch_dir = tmp_path / "scratch"
    use_case = IngestAndPrepareAudioUseCase(
        downloader=MediaDownloader(scratch_dir=scratch_dir),
        probe=MediaProbe(),
        audio_extractor=AudioExtractor(),
    )

    result = await use_case.execute(
        source=str(sample_video_path),
        job_id="test-e2e-job-001",
    )

    assert isinstance(result, IngestionResult)
    assert result.job_id == "test-e2e-job-001"
    assert result.source_path.exists()
    assert result.audio_wav_path.exists()
    assert len(result.sha256) == 64

    # Validate MediaProbe metadata
    assert result.probe.width == 1280
    assert result.probe.height == 720
    assert result.probe.duration == pytest.approx(2.0, 0.1)
    assert result.probe.has_audio is True

    # Validate output audio specification: 16kHz, mono, pcm_s16le
    extractor = AudioExtractor()
    audio_props = await extractor.verify_audio_properties(result.audio_wav_path)
    assert audio_props["codec_name"] == "pcm_s16le"
    assert audio_props["sample_rate"] == 16000
    assert audio_props["channels"] == 1

    # Validate EBU R128 loudness criteria
    assert result.loudness.integrated_loudness == pytest.approx(-16.0, abs=1.5)
    assert result.loudness.true_peak <= -1.5
