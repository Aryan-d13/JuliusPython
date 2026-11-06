"""Unit tests for FFmpegRenderEngine hardware acceleration and CPU fallback."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from julius.domain.models.render import LayoutMode, RenderPlan
from julius.infrastructure.media.render_engine import (
    FFmpegRenderEngine,
    RenderError,
    RenderTimeoutError,
)


@pytest.fixture
def sample_plan(tmp_path: Path) -> RenderPlan:
    fake_source = tmp_path / "source.mp4"
    fake_source.write_bytes(b"\x00" * 1024)
    out_video = tmp_path / "out.mp4"
    return RenderPlan(
        clip_id="clip-test-01",
        source_video_path=str(fake_source),
        output_video_path=str(out_video),
        start_time=0.0,
        end_time=5.0,
        layout=LayoutMode.BLURRED_BACKGROUND,
        target_width=1080,
        target_height=1920,
    )


@pytest.mark.asyncio
async def test_render_missing_source_file_raises_error(tmp_path: Path):
    engine = FFmpegRenderEngine()
    plan = RenderPlan(
        clip_id="clip-err",
        source_video_path=str(tmp_path / "non_existent.mp4"),
        output_video_path=str(tmp_path / "out.mp4"),
        start_time=0.0,
        end_time=5.0,
    )
    with pytest.raises(FileNotFoundError, match="Source video file does not exist"):
        await engine.render_clip(plan)


def test_is_nvenc_available_caching():
    engine = FFmpegRenderEngine()
    with patch("subprocess.run") as mock_sub:
        mock_sub.return_value = MagicMock(stdout="h264_nvenc NVIDIA NVENC encoder", returncode=0)
        assert engine.is_nvenc_available() is True
        # Second call should use cached value without running subprocess again
        assert engine.is_nvenc_available() is True
        assert mock_sub.call_count == 1


@pytest.mark.asyncio
async def test_render_automatic_fallback_from_nvenc_to_cpu(sample_plan: RenderPlan, tmp_path: Path):
    engine = FFmpegRenderEngine()
    engine._has_nvenc = True  # Pretend NVENC is available

    out_file = Path(sample_plan.output_video_path)

    # First call with NVENC fails with RenderError, second call with libx264 succeeds
    async def mock_execute(
        plan, filtergraph, output_label, encoder, output_path, clip_duration, progress_callback
    ):
        if encoder == "h264_nvenc":
            raise RenderError("GPU driver NVENC error")
        out_file.write_bytes(b"\x00" * 2048)
        return out_file

    with patch.object(engine, "_execute_ffmpeg_render", side_effect=mock_execute) as mock_exec:
        result = await engine.render_clip(sample_plan)
        assert result == out_file
        assert mock_exec.call_count == 2
        # Verify first call used NVENC and second fallback call used libx264
        assert mock_exec.call_args_list[0].kwargs["encoder"] == "h264_nvenc"
        assert mock_exec.call_args_list[1].kwargs["encoder"] == "libx264"


@pytest.mark.asyncio
async def test_render_timeout_raises_timeout_error(sample_plan: RenderPlan):
    engine = FFmpegRenderEngine(timeout_seconds=0.01)

    with patch("asyncio.create_subprocess_exec") as mock_exec:
        mock_proc = MagicMock()
        mock_proc.wait = AsyncMock(side_effect=TimeoutError())
        mock_exec.return_value = mock_proc

        with pytest.raises(RenderTimeoutError):
            await engine._execute_ffmpeg_render(
                plan=sample_plan,
                filtergraph="null",
                output_label="[v]",
                encoder="libx264",
                output_path=Path(sample_plan.output_video_path),
                clip_duration=5.0,
            )
