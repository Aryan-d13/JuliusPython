"""Unit tests for FFmpegFiltergraphBuilder."""

from pathlib import Path

from julius.domain.models.render import LayoutMode, RenderPlan
from julius.infrastructure.media.ffmpeg_builder import FFmpegFiltergraphBuilder


def test_builder_blurred_background_filtergraph():
    builder = FFmpegFiltergraphBuilder()
    plan = RenderPlan(
        clip_id="clip-001",
        source_video_path="source.mp4",
        output_video_path="out.mp4",
        start_time=10.0,
        end_time=40.0,
        layout=LayoutMode.BLURRED_BACKGROUND,
        target_width=1080,
        target_height=1920,
    )
    subtitle_path = Path("D:/Temp/test.ass")

    filtergraph, output_label = builder.build_filtergraph(plan=plan, subtitle_path=subtitle_path)

    assert "split=2[bg_src][fg_src]" in filtergraph
    assert "boxblur=25:5" in filtergraph
    assert "scale=1080:1920" in filtergraph
    assert "overlay=(W-w)/2:(H-h)/2" in filtergraph
    assert "ass=" in filtergraph
    assert r"D\\:/Temp/test.ass" in filtergraph
    assert output_label == "[final_v]"


def test_builder_center_crop_filtergraph():
    builder = FFmpegFiltergraphBuilder()
    plan = RenderPlan(
        clip_id="clip-002",
        source_video_path="source.mp4",
        output_video_path="out.mp4",
        start_time=0.0,
        end_time=30.0,
        layout=LayoutMode.CENTER_CROP,
        target_width=1080,
        target_height=1920,
    )
    subtitle_path = Path("C:/Subs/caption.ass")

    filtergraph, output_label = builder.build_filtergraph(plan=plan, subtitle_path=subtitle_path)

    assert "crop=ih*9/16:ih" in filtergraph
    assert "scale=1080:1920" in filtergraph
    assert "ass=" in filtergraph
    assert r"C\\:/Subs/caption.ass" in filtergraph
    assert output_label == "[final_v]"


def test_builder_without_subtitles():
    builder = FFmpegFiltergraphBuilder()
    plan = RenderPlan(
        clip_id="clip-003",
        source_video_path="source.mp4",
        output_video_path="out.mp4",
        start_time=5.0,
        end_time=25.0,
        layout=LayoutMode.BLURRED_BACKGROUND,
    )

    filtergraph, output_label = builder.build_filtergraph(plan=plan, subtitle_path=None)

    assert "ass=" not in filtergraph
    assert output_label == "[final_v]"


def test_builder_720p_resolution():
    builder = FFmpegFiltergraphBuilder()
    plan = RenderPlan(
        clip_id="clip-004",
        source_video_path="source.mp4",
        output_video_path="out.mp4",
        start_time=0.0,
        end_time=15.0,
        layout=LayoutMode.BLURRED_BACKGROUND,
        target_width=720,
        target_height=1280,
    )

    filtergraph, _ = builder.build_filtergraph(plan=plan, subtitle_path=None)
    assert "scale=720:1280" in filtergraph
    assert "force_original_aspect_ratio=decrease" in filtergraph


def test_builder_aspect_ratio_robustness():
    builder = FFmpegFiltergraphBuilder()
    # Test that vertical and non-standard ratios generate valid even-dimension scaling
    plan = RenderPlan(
        clip_id="clip-aspect",
        source_video_path="source.mp4",
        output_video_path="out.mp4",
        start_time=0.0,
        end_time=10.0,
        layout=LayoutMode.BLURRED_BACKGROUND,
        target_width=1080,
        target_height=1920,
    )
    filtergraph, _ = builder.build_filtergraph(plan=plan, subtitle_path=None)
    assert "scale=trunc(iw/2)*2:trunc(ih/2)*2" in filtergraph
    assert "force_original_aspect_ratio=decrease" in filtergraph
    assert "force_original_aspect_ratio=increase" in filtergraph
