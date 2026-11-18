"""FFmpeg Hardware-Accelerated Video Rendering Engine.

Implements IRenderEngine for vertical video composition, blurred canvas scaling,
burned ASS karaoke subtitles, and NVENC GPU encoding with automatic libx264 CPU fallback.
"""

import asyncio
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from julius.config.settings import get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.renderer import IRenderEngine
from julius.domain.models.render import RenderPlan
from julius.infrastructure.media.ffmpeg_builder import FFmpegFiltergraphBuilder

logger = get_logger("julius.media.render")


class RenderError(Exception):
    """Base exception for video composition and rendering failures."""


class RenderTimeoutError(RenderError):
    """Raised when an FFmpeg rendering subprocess exceeds its execution timeout."""


class HardwareAccelerationError(RenderError):
    """Raised when GPU NVENC encoding fails and CPU fallback is exhausted."""


class FFmpegRenderEngine(IRenderEngine):
    """Hardware-accelerated FFmpeg video rendering engine implementing IRenderEngine."""

    def __init__(
        self,
        ffmpeg_binary: str | None = None,
        builder: FFmpegFiltergraphBuilder | None = None,
        timeout_seconds: float = 300.0,
    ):
        settings = get_settings()
        self.ffmpeg_binary = ffmpeg_binary or settings.ffmpeg_binary
        self.builder = builder or FFmpegFiltergraphBuilder()
        self.timeout_seconds = timeout_seconds

        self._has_nvenc: bool | None = None

    def is_nvenc_available(self) -> bool:
        """Probes FFmpeg to verify if NVIDIA NVENC hardware acceleration is operational."""
        if self._has_nvenc is not None:
            return self._has_nvenc

        try:
            res = subprocess.run(
                [self.ffmpeg_binary, "-encoders"],
                capture_output=True,
                text=True,
                check=False,
                timeout=5.0,
            )
            self._has_nvenc = "h264_nvenc" in res.stdout
        except (subprocess.SubprocessError, OSError, TimeoutError) as exc:
            logger.warning("Failed to probe FFmpeg for NVENC support", error=str(exc))
            self._has_nvenc = False

        return self._has_nvenc

    async def render_clip(
        self,
        plan: RenderPlan,
        progress_callback: Callable[[float], None] | None = None,
        subtitle_path: Path | None = None,
    ) -> Path:
        """Executes single-pass vertical video rendering.

        Args:
            plan: Detailed rendering blueprint with timestamps, layout, and resolution.
            progress_callback: Optional progress reporter (0.0 to 1.0).
            subtitle_path: Optional path to pre-generated .ass subtitle file.

        Returns:
            Path to the completed vertical MP4 file.
        """
        source_path = Path(plan.source_video_path).resolve()
        if not source_path.exists():
            raise FileNotFoundError(f"Source video file does not exist: {source_path}")

        output_path = Path(plan.output_video_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        clip_duration = max(0.1, plan.end_time - plan.start_time)

        # 1. Build Filtergraph
        filtergraph, output_label = self.builder.build_filtergraph(
            plan=plan,
            subtitle_path=subtitle_path,
        )

        # 2. Determine Encoder Strategy (NVENC GPU -> libx264 CPU fallback)
        can_use_nvenc = plan.use_hardware_accel and self.is_nvenc_available()
        preferred_encoder = "h264_nvenc" if can_use_nvenc else "libx264"

        logger.info(
            "Starting video rendering",
            clip_id=plan.clip_id,
            duration=round(clip_duration, 2),
            layout=plan.layout.value,
            resolution=f"{plan.target_width}x{plan.target_height}",
            encoder=preferred_encoder,
            has_subtitles=subtitle_path is not None,
        )

        try:
            return await self._execute_ffmpeg_render(
                plan=plan,
                filtergraph=filtergraph,
                output_label=output_label,
                encoder=preferred_encoder,
                output_path=output_path,
                clip_duration=clip_duration,
                progress_callback=progress_callback,
            )
        except RenderError as exc:
            # If NVENC failed, attempt automatic fallback to CPU libx264
            if preferred_encoder == "h264_nvenc":
                logger.warning(
                    "NVENC hardware encoding failed; automatically falling back to CPU libx264",
                    error=str(exc),
                )
                return await self._execute_ffmpeg_render(
                    plan=plan,
                    filtergraph=filtergraph,
                    output_label=output_label,
                    encoder="libx264",
                    output_path=output_path,
                    clip_duration=clip_duration,
                    progress_callback=progress_callback,
                )
            raise

    async def _execute_ffmpeg_render(
        self,
        plan: RenderPlan,
        filtergraph: str,
        output_label: str,
        encoder: str,
        output_path: Path,
        clip_duration: float,
        progress_callback: Callable[[float], None] | None = None,
    ) -> Path:
        """Executes FFmpeg subprocess with safe argument list and progress monitoring."""
        if encoder == "h264_nvenc":
            video_codec_args = [
                "-c:v",
                "h264_nvenc",
                "-preset",
                "p4",
                "-tune",
                "hq",
                "-rc",
                "vbr",
                "-cq",
                "24",
                "-b:v",
                "2200k",
                "-maxrate",
                "3200k",
                "-bufsize",
                "4500k",
                "-pix_fmt",
                "yuv420p",
            ]
        else:
            video_codec_args = [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-maxrate",
                "3200k",
                "-bufsize",
                "4500k",
                "-pix_fmt",
                "yuv420p",
            ]

        cmd = [
            self.ffmpeg_binary,
            "-y",
            "-accurate_seek",
            "-ss",
            f"{plan.start_time:.3f}",
            "-to",
            f"{plan.end_time:.3f}",
            "-i",
            str(plan.source_video_path),
            "-filter_complex",
            filtergraph,
            "-map",
            output_label,
            "-map",
            "0:a?",
            *video_codec_args,
            "-af",
            "aresample=async=1",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            "-avoid_negative_ts",
            "make_zero",
            "-movflags",
            "+faststart",
            "-progress",
            "pipe:1",
            str(output_path),
        ]

        logger.debug("Executing FFmpeg command", encoder=encoder)

        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            # Monitor progress via pipe:1
            stderr_chunks: list[bytes] = []

            async def read_stdout():
                assert proc.stdout is not None
                time_pattern = re.compile(r"out_time_us=(\d+)")
                while True:
                    line = await proc.stdout.readline()
                    if not line:
                        break
                    line_str = line.decode("utf-8", errors="ignore").strip()
                    match = time_pattern.search(line_str)
                    if match and progress_callback:
                        current_micros = int(match.group(1))
                        current_seconds = current_micros / 1_000_000.0
                        fraction = min(1.0, max(0.0, current_seconds / clip_duration))
                        progress_callback(fraction)

            async def read_stderr():
                assert proc.stderr is not None
                while True:
                    chunk = await proc.stderr.read(4096)
                    if not chunk:
                        break
                    stderr_chunks.append(chunk)

            await asyncio.wait_for(
                asyncio.gather(read_stdout(), read_stderr(), proc.wait()),
                timeout=self.timeout_seconds,
            )

            if proc.returncode != 0:
                err_msg = b"".join(stderr_chunks).decode("utf-8", errors="ignore")
                logger.error(
                    "FFmpeg render failed", returncode=proc.returncode, stderr=err_msg[-500:]
                )
                if output_path.exists():
                    try:
                        output_path.unlink()
                    except OSError:
                        pass
                raise RenderError(
                    f"FFmpeg render process failed with code {proc.returncode}: {err_msg[-300:]}"
                )

            if not output_path.exists() or output_path.stat().st_size == 0:
                raise RenderError(f"Rendered video output file is missing or empty: {output_path}")

            logger.info(
                "Video render completed successfully",
                output_path=str(output_path),
                size_bytes=output_path.stat().st_size,
                encoder_used=encoder,
            )
            return output_path

        except (TimeoutError, asyncio.CancelledError) as exc:
            if proc is not None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                try:
                    await proc.wait()
                except Exception as wait_err:  # noqa: BLE001
                    logger.debug("render_cleanup_wait_error", error=str(wait_err))
            if output_path.exists():
                try:
                    output_path.unlink()
                except OSError:
                    pass
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise RenderTimeoutError(
                f"FFmpeg render exceeded timeout of {self.timeout_seconds} seconds"
            ) from exc
