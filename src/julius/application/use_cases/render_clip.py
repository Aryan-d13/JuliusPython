"""Use Case: Render Short-Form Vertical Video Clip.

Coordinates subtitle compilation, FFmpeg filtergraph construction, hardware-accelerated
video encoding, thumbnail generation, and output media verification.
"""

import subprocess
import time
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field

from julius.config.settings import get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.renderer import IRenderEngine
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.render import LayoutMode, RenderPlan, SubtitleStyle
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.media.probe import MediaProbe
from julius.infrastructure.media.render_engine import FFmpegRenderEngine
from julius.infrastructure.media.subtitles import SubtitleGenerator

logger = get_logger("julius.use_case.render")


class RenderResult(BaseModel):
    """Result data from a completed clip rendering operation."""

    clip_id: str = Field(..., description="Unique clip candidate identifier")
    video_path: Path = Field(..., description="Path to rendered 9:16 vertical MP4 video")
    subtitle_path: Path | None = Field(
        default=None, description="Path to generated ASS subtitle script"
    )
    thumbnail_path: Path | None = Field(
        default=None, description="Path to generated cover thumbnail"
    )
    duration: float = Field(..., ge=0.0, description="Actual rendered video duration in seconds")
    width: int = Field(..., gt=0, description="Actual horizontal resolution in pixels")
    height: int = Field(..., gt=0, description="Actual vertical resolution in pixels")
    render_time_seconds: float = Field(
        ..., ge=0.0, description="Total rendering latency in seconds"
    )
    encoder_used: str = Field(..., description="Video encoder utilized (h264_nvenc, libx264)")


class RenderClipUseCase:
    """Orchestrates single-pass rendering of a clip candidate."""

    def __init__(
        self,
        render_engine: IRenderEngine | None = None,
        subtitle_generator: SubtitleGenerator | None = None,
        probe: MediaProbe | None = None,
    ):
        settings = get_settings()
        self.render_engine = render_engine or FFmpegRenderEngine(
            ffmpeg_binary=settings.ffmpeg_binary,
            timeout_seconds=300.0,
        )
        self.subtitle_generator = subtitle_generator or SubtitleGenerator()
        self.probe = probe or MediaProbe(ffprobe_binary=settings.ffprobe_binary)
        self.settings = settings

    async def execute(
        self,
        source_video: Path | str,
        clip: ClipCandidate,
        transcript: TranscriptEntity | None = None,
        output_dir: Path | None = None,
        layout: LayoutMode = LayoutMode.BLURRED_BACKGROUND,
        subtitle_style: SubtitleStyle | None = None,
        target_width: int = 1080,
        target_height: int = 1920,
        use_hardware_accel: bool = True,
        generate_subtitles: bool = True,
        copy_text: str | None = None,
        progress_callback: Callable[[float], None] | None = None,
    ) -> RenderResult:
        """Executes clip rendering workflow."""
        start_time = time.perf_counter()
        source_path = Path(source_video).resolve()
        if not source_path.exists():
            raise FileNotFoundError(f"Source video file not found: {source_path}")

        target_dir = Path(
            output_dir or (self.settings.temp_dir / "rendered" / clip.job_id)
        ).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        output_video_path = target_dir / f"{clip.id}.mp4"
        output_sub_path = target_dir / f"{clip.id}.ass"
        output_thumb_path = target_dir / f"{clip.id}.webp"

        logger.info(
            "Executing clip render use case",
            clip_id=clip.id,
            source=source_path.name,
            layout=layout.value,
            resolution=f"{target_width}x{target_height}",
            start=clip.start_time,
            end=clip.end_time,
        )

        # 1. Generate dynamic ASS subtitles if requested
        sub_file: Path | None = None
        if generate_subtitles and transcript is not None:
            # Calculate video top edge offset for accurate POV headline positioning (20px above video)
            video_top = 656.0  # Default 16:9 centered on 1080x1920
            if layout == LayoutMode.BLURRED_BACKGROUND:
                try:
                    probe_res = await self.probe.probe(source_path)
                    if probe_res.width > 0 and probe_res.height > 0:
                        aspect = probe_res.width / probe_res.height
                        fg_height = min(float(target_height), round(target_width / aspect))
                        video_top = (target_height - fg_height) / 2.0
                except Exception as exc:
                    logger.warning(
                        "Failed to probe video dimensions for POV positioning, using default 16:9",
                        error=str(exc),
                    )
            elif layout in (LayoutMode.CENTER_CROP, LayoutMode.SPLIT_SCREEN):
                video_top = 0.0

            words = transcript.get_words_between(clip.start_time, clip.end_time)
            sub_file = self.subtitle_generator.generate_ass(
                words=words,
                clip_start=clip.start_time,
                clip_end=clip.end_time,
                output_path=output_sub_path,
                style=subtitle_style,
                language=clip.language,
                copy_text=copy_text,
                video_top_offset=video_top,
            )

        # 2. Build RenderPlan
        plan = RenderPlan(
            clip_id=clip.id,
            source_video_path=str(source_path),
            output_video_path=str(output_video_path),
            start_time=clip.start_time,
            end_time=clip.end_time,
            layout=layout,
            subtitle_style=subtitle_style or SubtitleStyle(),
            target_width=target_width,
            target_height=target_height,
            use_hardware_accel=use_hardware_accel,
        )

        # 3. Execute Render
        if hasattr(self.render_engine, "render_clip"):
            # Check signature accepts subtitle_path
            try:
                rendered_path = await self.render_engine.render_clip(
                    plan=plan,
                    progress_callback=progress_callback,
                    subtitle_path=sub_file,
                )
            except TypeError:
                rendered_path = await self.render_engine.render_clip(
                    plan=plan,
                    progress_callback=progress_callback,
                )
        else:
            raise NotImplementedError("Render engine does not implement render_clip")

        # 4. Generate Thumbnail (.webp)
        thumb_path = self._generate_thumbnail(
            video_path=rendered_path,
            output_path=output_thumb_path,
        )

        # 5. Technical Probe Verification
        probe_res = await self.probe.probe(rendered_path)
        elapsed = time.perf_counter() - start_time

        encoder_used = (
            "h264_nvenc"
            if (
                use_hardware_accel
                and getattr(self.render_engine, "is_nvenc_available", lambda: False)()
            )
            else "libx264"
        )

        logger.info(
            "Clip render use case finished",
            clip_id=clip.id,
            rendered_path=str(rendered_path),
            duration=probe_res.duration,
            resolution=f"{probe_res.width}x{probe_res.height}",
            render_time=round(elapsed, 2),
        )

        return RenderResult(
            clip_id=clip.id,
            video_path=rendered_path,
            subtitle_path=sub_file if (sub_file and sub_file.exists()) else None,
            thumbnail_path=thumb_path if (thumb_path and thumb_path.exists()) else None,
            duration=probe_res.duration,
            width=probe_res.width,
            height=probe_res.height,
            render_time_seconds=round(elapsed, 2),
            encoder_used=encoder_used,
        )

    def _generate_thumbnail(self, video_path: Path, output_path: Path) -> Path | None:
        """Extracts a high-quality frame for the clip thumbnail."""
        try:
            cmd = [
                self.settings.ffmpeg_binary,
                "-y",
                "-ss",
                "0.5",
                "-i",
                str(video_path),
                "-vframes",
                "1",
                "-q:v",
                "80",
                str(output_path),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=10.0)
            if res.returncode == 0 and output_path.exists():
                return output_path
        except (subprocess.SubprocessError, OSError, TimeoutError) as exc:
            logger.warning("Failed to generate thumbnail for clip", error=str(exc))
        return None
