"""Use Case: Transcribe Audio Track with Word-Level Timestamps.

Orchestrates speech-to-text inference via ITranscriptionService, manages
persistent caching, records execution metrics, and produces TranscriptEntity models.
"""

import time
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from julius.config.settings import get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.transcriber import ITranscriptionService
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.audio.transcription_cache import TranscriptionCache
from julius.infrastructure.audio.whisper_engine import WhisperEngine
from julius.infrastructure.media.downloader import MediaDownloader

logger = get_logger("julius.use_case.transcribe")


class TranscriptionResult(BaseModel):
    """Aggregate result from the speech-to-text transcription workflow."""

    job_id: str = Field(..., description="Unique job execution identifier")
    transcript: TranscriptEntity = Field(
        ..., description="Full structured transcript with word alignments"
    )
    cached: bool = Field(..., description="Whether the transcript was served from persistent cache")
    execution_time_seconds: float = Field(
        ..., ge=0.0, description="Inference or cache retrieval latency in seconds"
    )
    device_used: str = Field(..., description="Compute hardware utilized (e.g. cuda, cpu)")
    detected_language: str = Field(..., description="Identified spoken language ISO code")
    language_probability: float | None = Field(
        default=None, description="Confidence of language detection"
    )


class TranscribeAudioUseCase:
    """Coordinates speech recognition, language detection, and transcript persistence."""

    def __init__(
        self,
        transcription_service: ITranscriptionService | None = None,
        cache: TranscriptionCache | None = None,
        downloader: MediaDownloader | None = None,
    ):
        settings = get_settings()
        self.transcription_service = transcription_service or WhisperEngine(
            model_name=settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            beam_size=settings.whisper_beam_size,
            vad_filter=settings.whisper_vad_enabled,
        )
        self.cache = cache or TranscriptionCache(
            cache_dir=settings.temp_dir / "cache" / "transcripts"
        )
        self.downloader = downloader or MediaDownloader(scratch_dir=settings.temp_dir)

    async def execute(
        self,
        audio_path: Path,
        job_id: str | None = None,
        language: str | None = None,
        force_refresh: bool = False,
        audio_sha256: str | None = None,
    ) -> TranscriptionResult:
        """Executes audio transcription with persistent caching and telemetry.

        Args:
            audio_path: Path to normalized 16kHz mono WAV file.
            job_id: Optional job identifier (auto-generated if omitted).
            language: Optional language ISO code ('en', 'hi', or None for auto-detection).
            force_refresh: If True, bypasses cache and re-runs inference.
            audio_sha256: Optional precomputed audio hash to avoid recalculating.

        Returns:
            TranscriptionResult containing transcript and performance metrics.
        """
        active_job_id = job_id or f"job-{uuid4().hex[:12]}"
        resolved_path = Path(audio_path).resolve()

        # Compute audio hash if not provided
        sha256_hash = audio_sha256 or await self.downloader.compute_sha256(resolved_path)

        # Get service properties for cache key
        model_name = getattr(self.transcription_service, "model_name", "large-v3-turbo")
        beam_size = getattr(self.transcription_service, "beam_size", 5)
        vad_filter = getattr(self.transcription_service, "vad_filter", True)

        cache_key = self.cache.compute_cache_key(
            audio_sha256=sha256_hash,
            model_name=model_name,
            language=language,
            beam_size=beam_size,
            vad_enabled=vad_filter,
        )

        # 1. Check persistent cache
        if not force_refresh:
            cached_transcript = self.cache.get(cache_key)
            if cached_transcript:
                device_attr = getattr(self.transcription_service, "actual_device", None) or getattr(
                    self.transcription_service, "device", "cache"
                )
                device_used = str(device_attr) if device_attr is not None else "cache"
                logger.info(
                    "Serving transcript from cache",
                    job_id=active_job_id,
                    cache_key=cache_key,
                    language=cached_transcript.language,
                )
                return TranscriptionResult(
                    job_id=active_job_id,
                    transcript=cached_transcript,
                    cached=True,
                    execution_time_seconds=0.0,
                    device_used=device_used,
                    detected_language=cached_transcript.language,
                    language_probability=cached_transcript.language_probability,
                )

        # 2. Run inference via transcription service
        t0 = time.time()
        logger.info(
            "Executing transcription inference",
            job_id=active_job_id,
            audio_path=str(resolved_path),
            language=language or "auto",
        )

        transcript = await self.transcription_service.transcribe(
            resolved_path,
            language=language,
        )
        elapsed = time.time() - t0

        device_attr = getattr(self.transcription_service, "actual_device", None) or getattr(
            self.transcription_service, "device", "unknown"
        )
        device_used = str(device_attr) if device_attr is not None else "unknown"

        # 3. Save to persistent cache
        self.cache.set(cache_key, transcript)

        logger.info(
            "Transcription completed and cached",
            job_id=active_job_id,
            elapsed_seconds=round(elapsed, 2),
            device=device_used,
            language=transcript.language,
        )

        return TranscriptionResult(
            job_id=active_job_id,
            transcript=transcript,
            cached=False,
            execution_time_seconds=round(elapsed, 3),
            device_used=device_used,
            detected_language=transcript.language,
            language_probability=transcript.language_probability,
        )
