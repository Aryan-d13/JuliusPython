"""MediaProbe Infrastructure Adapter.

Executes ffprobe subprocess to inspect multimedia containers and streams asynchronously.
"""

import asyncio
import json
from pathlib import Path

from julius.core.logging import get_logger
from julius.domain.models.media import MediaProbeResult

logger = get_logger("julius.media.probe")


class MediaProbe:
    """Inspects multimedia containers using ffprobe."""

    def __init__(self, ffprobe_binary: str = "ffprobe", timeout_seconds: float = 30.0):
        self.ffprobe_binary = ffprobe_binary
        self.timeout_seconds = timeout_seconds

    async def probe(self, file_path: Path) -> MediaProbeResult:
        """Executes ffprobe against a local file and parses technical streams."""
        resolved_path = Path(file_path).resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"File not found: {resolved_path}")

        cmd = [
            self.ffprobe_binary,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(resolved_path),
        ]

        logger.debug("Executing ffprobe probe", path=str(resolved_path))

        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=self.timeout_seconds,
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
                    logger.debug("probe_cleanup_wait_error", error=str(wait_err))
            if isinstance(exc, asyncio.CancelledError):
                raise
            logger.error("ffprobe timed out", timeout=self.timeout_seconds, path=str(resolved_path))
            raise TimeoutError(
                f"ffprobe timed out after {self.timeout_seconds}s for {resolved_path}"
            ) from exc

        if proc.returncode != 0:
            error_msg = stderr.decode("utf-8", errors="replace").strip()
            logger.error("ffprobe process failed", code=proc.returncode, stderr=error_msg)
            raise RuntimeError(f"ffprobe failed: {error_msg}")

        try:
            data = json.loads(stdout.decode("utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Failed to decode ffprobe JSON: {exc}") from exc

        return self._parse_probe_data(data, resolved_path)

    def _parse_probe_data(self, data: dict, file_path: Path) -> MediaProbeResult:
        streams = data.get("streams", [])
        fmt = data.get("format", {})

        video_stream: dict | None = next(
            (s for s in streams if s.get("codec_type") == "video"),
            None,
        )
        audio_stream: dict | None = next(
            (s for s in streams if s.get("codec_type") == "audio"),
            None,
        )

        if not video_stream and not audio_stream:
            raise RuntimeError(f"No valid video or audio stream found in {file_path}")

        # Parse duration
        duration: float = 0.0
        if fmt.get("duration"):
            duration = float(fmt["duration"])
        elif video_stream and video_stream.get("duration"):
            duration = float(video_stream["duration"])
        elif audio_stream and audio_stream.get("duration"):
            duration = float(audio_stream["duration"])

        if duration <= 0.0:
            duration = 1.0  # Fallback duration for single frame / edge stream

        # Parse Video Metrics
        width = int(video_stream.get("width", 1920)) if video_stream else 1920
        height = int(video_stream.get("height", 1080)) if video_stream else 1080
        video_codec = video_stream.get("codec_name", "unknown") if video_stream else "none"
        pixel_format = video_stream.get("pix_fmt") if video_stream else None

        # Parse framerate (r_frame_rate and avg_frame_rate)
        def _parse_rate(rate_str: str | None) -> float:
            if not rate_str:
                return 30.0
            if "/" in rate_str:
                num, den = rate_str.split("/", 1)
                if float(den) > 0:
                    return float(num) / float(den)
            try:
                return float(rate_str)
            except ValueError:
                return 30.0

        fps = _parse_rate(video_stream.get("r_frame_rate")) if video_stream else 30.0
        avg_fps = _parse_rate(video_stream.get("avg_frame_rate")) if video_stream else fps

        # Parse Audio Metrics
        audio_codec = audio_stream.get("codec_name") if audio_stream else None
        audio_sample_rate = (
            int(audio_stream["sample_rate"])
            if audio_stream and "sample_rate" in audio_stream
            else None
        )
        audio_channels = (
            int(audio_stream["channels"]) if audio_stream and "channels" in audio_stream else None
        )

        # Container metrics
        container_format = fmt.get("format_name")
        file_size = int(fmt["size"]) if "size" in fmt else file_path.stat().st_size
        bitrate = int(fmt["bit_rate"]) if "bit_rate" in fmt else None

        return MediaProbeResult(
            duration=round(duration, 3),
            width=width,
            height=height,
            fps=round(fps, 3),
            avg_fps=round(avg_fps, 3),
            video_codec=video_codec,
            pixel_format=pixel_format,
            container_format=container_format,
            file_size=file_size,
            audio_codec=audio_codec,
            audio_sample_rate=audio_sample_rate,
            audio_channels=audio_channels,
            bitrate=bitrate,
        )
