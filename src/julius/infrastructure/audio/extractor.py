"""Audio Extraction and Normalization Infrastructure Adapter.

Extracts speech tracks from multimedia files and resamples to 16kHz mono PCM WAV
with EBU R128 loudness normalization.
"""

import asyncio
import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

from julius.core.logging import get_logger
from julius.infrastructure.media.probe import MediaProbe

logger = get_logger("julius.audio.extractor")


class AudioExtractionError(Exception):
    """Base exception for audio extraction and conversion failures."""


class NoAudioStreamError(AudioExtractionError):
    """Raised when an ingested video container does not contain any audio track."""


class AudioExtractionTimeoutError(AudioExtractionError):
    """Raised when audio extraction exceeds configured timeout."""


class LoudnessMetrics(BaseModel):
    """Measured EBU R128 broadcast loudness statistics."""

    integrated_loudness: float = Field(..., description="Integrated loudness in LUFS")
    true_peak: float = Field(..., description="Maximum true peak level in dBTP")
    loudness_range: float = Field(..., description="Loudness range in LU")


class AudioExtractor:
    """Extracts, resamples, and normalizes audio streams from media containers."""

    def __init__(
        self,
        ffmpeg_binary: str = "ffmpeg",
        ffprobe_binary: str = "ffprobe",
        timeout_seconds: float = 120.0,
    ):
        self.ffmpeg_binary = ffmpeg_binary
        self.ffprobe_binary = ffprobe_binary
        self.timeout_seconds = timeout_seconds
        self.probe_service = MediaProbe(ffprobe_binary=ffprobe_binary)

    async def extract_and_normalize(
        self,
        input_video_path: Path,
        output_wav_path: Path,
        target_lufs: float = -16.0,
        true_peak_dbtp: float = -1.5,
    ) -> Path:
        """Extracts audio to 16,000 Hz, 1 channel (mono), 16-bit PCM WAV with EBU R128 normalization.

        Args:
            input_video_path: Path to source video/audio media file.
            output_wav_path: Destination path for normalized WAV file.
            target_lufs: Target integrated loudness (default -16.0 LUFS).
            true_peak_dbtp: Maximum allowable true peak (default -1.5 dBTP).

        Returns:
            Path to the output normalized WAV file.

        Raises:
            FileNotFoundError: If input video does not exist.
            NoAudioStreamError: If media lacks an audio stream.
            AudioExtractionError: If FFmpeg returns a non-zero exit code.
            AudioExtractionTimeoutError: If extraction times out.
        """
        resolved_input = Path(input_video_path).resolve()
        resolved_output = Path(output_wav_path).resolve()

        if not resolved_input.exists():
            raise FileNotFoundError(f"Input media file not found: {resolved_input}")

        # Check stream presence via probe
        try:
            probe_result = await self.probe_service.probe(resolved_input)
        except Exception as exc:
            raise AudioExtractionError(
                f"Cannot inspect media streams for audio extraction: {exc}"
            ) from exc

        if not probe_result.has_audio:
            raise NoAudioStreamError(f"Video contains no audio stream: {resolved_input}")

        resolved_output.parent.mkdir(parents=True, exist_ok=True)

        # Build FFmpeg command with EBU R128 loudness filter and 16kHz resampling
        af_filter = f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA=11,aresample=16000"
        cmd = [
            self.ffmpeg_binary,
            "-y",
            "-i",
            str(resolved_input),
            "-vn",
            "-af",
            af_filter,
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(resolved_output),
        ]

        effective_timeout = max(
            self.timeout_seconds,
            float(probe_result.duration or 0.0) * 1.5,
        )

        logger.debug(
            "Executing audio extraction",
            input=str(resolved_input),
            output=str(resolved_output),
            effective_timeout=effective_timeout,
        )

        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            _stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=effective_timeout,
            )
        except (TimeoutError, asyncio.CancelledError) as exc:
            if proc is not None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                try:
                    await proc.wait()
                except Exception as wait_err:  # noqa: BLE001
                    logger.debug("extractor_cleanup_wait_error", error=str(wait_err))
            if resolved_output.exists():
                try:
                    resolved_output.unlink()
                except OSError:
                    pass
            if isinstance(exc, asyncio.CancelledError):
                raise
            logger.error("Audio extraction timed out", timeout=effective_timeout)
            raise AudioExtractionTimeoutError(
                f"Audio extraction timed out after {effective_timeout:.1f}s"
            ) from exc

        if proc.returncode != 0:
            error_msg = stderr.decode("utf-8", errors="replace").strip()
            logger.error("FFmpeg audio extraction failed", code=proc.returncode, stderr=error_msg)
            raise AudioExtractionError(f"FFmpeg audio extraction failed: {error_msg}")

        logger.info(
            "Audio extracted and normalized successfully",
            output_wav=str(resolved_output),
        )
        return resolved_output

    async def measure_loudness(self, audio_path: Path) -> LoudnessMetrics:
        """Measures the integrated loudness, true peak, and LRA using FFmpeg's loudnorm filter."""
        resolved_path = Path(audio_path).resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"Audio file not found: {resolved_path}")

        cmd = [
            self.ffmpeg_binary,
            "-i",
            str(resolved_path),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        _, stderr_bytes = await proc.communicate()
        stderr_text = stderr_bytes.decode("utf-8", errors="replace")

        # Find the JSON block printed by loudnorm filter in stderr
        json_match = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", stderr_text, re.DOTALL)
        if not json_match:
            # Fallback search for any balanced JSON block
            json_match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_text, re.DOTALL)

        if not json_match:
            raise RuntimeError(
                f"Could not parse loudnorm metrics JSON from FFmpeg output: {stderr_text[-500:]}"
            )

        data = json.loads(json_match.group(0))

        # Use output_i if available (post-normalization), else input_i
        i_lufs = float(data.get("output_i", data.get("input_i", -16.0)))
        tp_dbtp = float(data.get("output_tp", data.get("input_tp", -1.5)))
        lra = float(data.get("output_lra", data.get("input_lra", 0.0)))

        return LoudnessMetrics(
            integrated_loudness=round(i_lufs, 2),
            true_peak=round(tp_dbtp, 2),
            loudness_range=round(lra, 2),
        )

    async def verify_audio_properties(self, wav_path: Path) -> dict:
        """Inspects technical stream parameters of a WAV file using ffprobe."""
        resolved_path = Path(wav_path).resolve()
        probe_res = await self.probe_service.probe(resolved_path)
        return {
            "codec_name": probe_res.audio_codec,
            "sample_rate": probe_res.audio_sample_rate,
            "channels": probe_res.audio_channels,
            "duration": probe_res.duration,
        }
