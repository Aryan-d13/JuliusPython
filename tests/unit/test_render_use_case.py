"""Unit tests for RenderClipUseCase."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from julius.application.use_cases.render_clip import RenderClipUseCase, RenderResult
from julius.domain.interfaces.renderer import IRenderEngine
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.media import MediaProbeResult
from julius.domain.models.render import LayoutMode
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.infrastructure.media.probe import MediaProbe


@pytest.fixture
def sample_clip() -> ClipCandidate:
    return ClipCandidate(
        id="clip-usecase-01",
        job_id="job-render-test",
        start_time=2.0,
        end_time=12.0,
        title="Test Clip",
        hook="Hook text",
        virality_score=90,
        rationale="Rationale",
    )


@pytest.fixture
def mock_render_engine(tmp_path: Path) -> IRenderEngine:
    engine = MagicMock(spec=IRenderEngine)
    rendered_video = tmp_path / "mock_rendered.mp4"
    rendered_video.write_bytes(b"\x00" * 4096)
    engine.render_clip = AsyncMock(return_value=rendered_video)
    engine.is_nvenc_available = MagicMock(return_value=True)
    return engine


@pytest.fixture
def mock_probe() -> MediaProbe:
    probe = MagicMock(spec=MediaProbe)
    probe.probe = AsyncMock(
        return_value=MediaProbeResult(
            duration=10.0,
            width=1080,
            height=1920,
            fps=30.0,
            video_codec="h264",
            audio_codec="aac",
            has_audio=True,
            is_vertical=True,
        )
    )
    return probe


@pytest.mark.asyncio
async def test_render_clip_use_case_success(
    tmp_path: Path,
    sample_clip: ClipCandidate,
    mock_render_engine: IRenderEngine,
    mock_probe: MediaProbe,
):
    source_vid = tmp_path / "source.mp4"
    source_vid.write_bytes(b"\x00" * 2048)

    transcript = TranscriptEntity(
        language="en",
        duration=20.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=2.0,
                end=12.0,
                text="Hello world clip subtitle test.",
                words=[WordTiming(word="Hello", start=2.0, end=3.0)],
            )
        ],
    )

    use_case = RenderClipUseCase(
        render_engine=mock_render_engine,
        probe=mock_probe,
    )

    result = await use_case.execute(
        source_video=source_vid,
        clip=sample_clip,
        transcript=transcript,
        output_dir=tmp_path / "out",
        layout=LayoutMode.BLURRED_BACKGROUND,
        generate_subtitles=True,
    )

    assert isinstance(result, RenderResult)
    assert result.clip_id == "clip-usecase-01"
    assert result.width == 1080
    assert result.height == 1920
    assert result.duration == 10.0
    assert result.video_path.exists()
    assert result.subtitle_path is not None
    assert result.subtitle_path.exists()


@pytest.mark.asyncio
async def test_render_clip_use_case_missing_source_raises_error(
    sample_clip: ClipCandidate, mock_render_engine: IRenderEngine, mock_probe: MediaProbe
):
    use_case = RenderClipUseCase(render_engine=mock_render_engine, probe=mock_probe)
    with pytest.raises(FileNotFoundError, match="Source video file not found"):
        await use_case.execute(
            source_video=Path("non_existent_source.mp4"),
            clip=sample_clip,
        )
