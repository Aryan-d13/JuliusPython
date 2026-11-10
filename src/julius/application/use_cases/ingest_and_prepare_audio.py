"""Use Case: Ingest Media and Prepare Normalized Audio Track.

Orchestrates media acquisition, container validation via ffprobe,
and EBU R128 loudness-normalized 16kHz mono audio extraction.
"""

from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from julius.config.settings import get_settings
from julius.core.logging import get_logger
from julius.domain.models.media import MediaProbeResult
from julius.infrastructure.audio.extractor import AudioExtractor, LoudnessMetrics
from julius.infrastructure.media.downloader import MediaDownloader
from julius.infrastructure.media.probe import MediaProbe

logger = get_logger("julius.use_case.ingest")


class IngestionResult(BaseModel):
    """Aggregate result from the media ingestion and audio preparation pipeline."""

    job_id: str = Field(..., description="Unique job execution identifier")
    source_path: Path = Field(..., description="Path to isolated raw media file in scratch storage")
    sha256: str = Field(..., description="SHA-256 content checksum of the ingested media")
    probe: MediaProbeResult = Field(..., description="Technical stream properties of input media")
    audio_wav_path: Path = Field(..., description="Path to normalized 16kHz mono PCM WAV file")
    loudness: LoudnessMetrics = Field(
        ..., description="Measured EBU R128 broadcast loudness statistics"
    )


class IngestAndPrepareAudioUseCase:
    """Coordinates downloading, probing, and audio normalization for a video processing job."""

    def __init__(
        self,
        downloader: MediaDownloader | None = None,
        probe: MediaProbe | None = None,
        audio_extractor: AudioExtractor | None = None,
    ):
        settings = get_settings()
        self.downloader = downloader or MediaDownloader(
            scratch_dir=settings.temp_dir,
            max_resolution_height=settings.download_max_height,
        )
        self.probe = probe or MediaProbe(ffprobe_binary=settings.ffprobe_binary)
        self.audio_extractor = audio_extractor or AudioExtractor(
            ffmpeg_binary=settings.ffmpeg_binary,
            ffprobe_binary=settings.ffprobe_binary,
        )

    async def execute(
        self,
        source: str,
        job_id: str | None = None,
        progress_callback: Callable[..., None] | None = None,
    ) -> IngestionResult:
        """Executes the ingestion and audio preparation workflow.

        Args:
            source: Local filesystem path or remote URL to video.
            job_id: Optional unique job identifier (auto-generated if omitted).
            progress_callback: Optional callback receiving (stage_name, progress_fraction, [metadata]).

        Returns:
            IngestionResult containing paths, probe metadata, and loudness measurements.
        """
        active_job_id = job_id or f"job-{uuid4().hex[:12]}"
        logger.info("Starting ingestion workflow", job_id=active_job_id, source=source)

        # 1. Download / Ingest source
        if progress_callback:
            try:
                progress_callback("INGESTING", 0.0, None)
            except TypeError:
                progress_callback("INGESTING", 0.0)

        def _on_download_progress(p: float, meta: dict | None = None):
            if progress_callback:
                try:
                    progress_callback("INGESTING", p, meta)
                except TypeError:
                    progress_callback("INGESTING", p)

        local_source_path, sha256_hash = await self.downloader.ingest(
            source=source,
            job_id=active_job_id,
            progress_callback=_on_download_progress,
        )

        # 2. Probe media container
        if progress_callback:
            progress_callback("PROBING", 0.5)

        probe_result = await self.probe.probe(local_source_path)
        logger.info(
            "Media probed successfully",
            job_id=active_job_id,
            duration=probe_result.duration,
            resolution=f"{probe_result.width}x{probe_result.height}",
            codec=probe_result.video_codec,
            has_audio=probe_result.has_audio,
        )

        # 3. Extract and normalize audio track to 16kHz mono PCM WAV
        if progress_callback:
            progress_callback("EXTRACTING_AUDIO", 0.7)

        output_wav = local_source_path.parent / "audio_16k_normalized.wav"
        normalized_wav = await self.audio_extractor.extract_and_normalize(
            input_video_path=local_source_path,
            output_wav_path=output_wav,
            target_lufs=-16.0,
            true_peak_dbtp=-1.5,
        )

        # 4. Verify broadcast loudness compliance
        loudness = await self.audio_extractor.measure_loudness(normalized_wav)
        logger.info(
            "Loudness measured",
            job_id=active_job_id,
            i_lufs=loudness.integrated_loudness,
            tp_dbtp=loudness.true_peak,
        )

        if progress_callback:
            progress_callback("READY", 1.0)

        return IngestionResult(
            job_id=active_job_id,
            source_path=local_source_path,
            sha256=sha256_hash,
            probe=probe_result,
            audio_wav_path=normalized_wav,
            loudness=loudness,
        )
