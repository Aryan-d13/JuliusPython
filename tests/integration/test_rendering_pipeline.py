"""Integration tests for Phase 5 Subtitle Engine & Hardware-Accelerated Video Rendering.

Executes real end-to-end rendering using synthetic FFmpeg video fixtures,
validates ASS karaoke subtitles (English & Hindi Devanagari), burned filtergraphs,
vertical 9:16 composition, and technical stream properties via ffprobe.
"""

from pathlib import Path

import pytest

from julius.application.use_cases.render_clip import RenderClipUseCase, RenderResult
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.render import LayoutMode
from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)
from julius.infrastructure.media.probe import MediaProbe


@pytest.mark.asyncio
async def test_end_to_end_rendering_with_blurred_background_and_subtitles(
    sample_video_path: Path, tmp_path: Path
):
    """Executes a real vertical 1080x1920 render with burned subtitles and blurred background."""
    output_dir = tmp_path / "rendered_output"

    clip = ClipCandidate(
        id="test-render-clip-001",
        job_id="job-integration-render",
        start_time=0.2,
        end_time=1.8,
        title="High Retention Synthetic Test",
        hook="Testing vertical rendering pipeline.",
        virality_score=95,
        rationale="Synthetic verification clip.",
        language="en",
    )

    transcript = TranscriptEntity(
        language="en",
        duration=2.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=0.2,
                end=1.8,
                text="Testing vertical rendering pipeline.",
                words=[
                    WordTiming(word="Testing", start=0.2, end=0.6),
                    WordTiming(word="vertical", start=0.65, end=1.0),
                    WordTiming(word="rendering", start=1.05, end=1.4),
                    WordTiming(word="pipeline.", start=1.45, end=1.8),
                ],
            )
        ],
    )

    use_case = RenderClipUseCase()

    result = await use_case.execute(
        source_video=sample_video_path,
        clip=clip,
        transcript=transcript,
        output_dir=output_dir,
        layout=LayoutMode.BLURRED_BACKGROUND,
        target_width=1080,
        target_height=1920,
        generate_subtitles=True,
    )

    assert isinstance(result, RenderResult)
    assert result.video_path.exists()
    assert result.video_path.stat().st_size > 0

    # Verify subtitle file was created
    assert result.subtitle_path is not None
    assert result.subtitle_path.exists()
    sub_text = result.subtitle_path.read_text(encoding="utf-8")
    assert "{\\k" in sub_text
    assert "TESTING" in sub_text or "Testing" in sub_text

    # Verify thumbnail was created
    assert result.thumbnail_path is not None
    assert result.thumbnail_path.exists()

    # Technical stream verification via ffprobe
    probe = MediaProbe()
    probe_res = await probe.probe(result.video_path)

    assert probe_res.width == 1080
    assert probe_res.height == 1920
    assert probe_res.is_vertical is True
    assert probe_res.duration == pytest.approx(1.6, abs=0.2)
    assert probe_res.has_audio is True
    assert probe_res.video_codec == "h264"
    assert probe_res.audio_codec == "aac"


@pytest.mark.asyncio
async def test_end_to_end_rendering_hindi_devanagari_subtitles_center_crop(
    sample_video_path: Path, tmp_path: Path
):
    """Executes center-crop 720x1280 vertical render with burned Hindi Devanagari subtitles."""
    output_dir = tmp_path / "hindi_rendered"

    clip = ClipCandidate(
        id="test-hindi-clip-002",
        job_id="job-hi-render",
        start_time=0.1,
        end_time=1.9,
        title="हिंदी सबटाइटल रेंडर",
        hook="नमस्ते दोस्तों यह एक परीक्षण है.",
        virality_score=92,
        rationale="Hindi Devanagari test.",
        language="hi",
    )

    transcript = TranscriptEntity(
        language="hi",
        duration=2.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=0.1,
                end=1.9,
                text="नमस्ते दोस्तों यह एक परीक्षण है.",
                words=[
                    WordTiming(word="नमस्ते", start=0.1, end=0.7),
                    WordTiming(word="दोस्तों", start=0.75, end=1.2),
                    WordTiming(word="परीक्षण", start=1.25, end=1.9),
                ],
            )
        ],
    )

    use_case = RenderClipUseCase()

    result = await use_case.execute(
        source_video=sample_video_path,
        clip=clip,
        transcript=transcript,
        output_dir=output_dir,
        layout=LayoutMode.CENTER_CROP,
        target_width=720,
        target_height=1280,
        generate_subtitles=True,
    )

    assert result.video_path.exists()
    assert result.subtitle_path is not None

    # Check Devanagari text in generated .ass file
    sub_text = result.subtitle_path.read_text(encoding="utf-8")
    assert "नमस्ते" in sub_text
    assert "दोस्तों" in sub_text

    # Probe 720p output
    probe = MediaProbe()
    probe_res = await probe.probe(result.video_path)
    assert probe_res.width == 720
    assert probe_res.height == 1280
    assert probe_res.is_vertical is True
