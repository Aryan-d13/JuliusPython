"""Unit tests for SubtitleGenerator and ASS Karaoke typography engine."""

from pathlib import Path

import pytest

from julius.domain.models.render import SubtitleStyle
from julius.domain.models.transcript import WordTiming
from julius.infrastructure.media.subtitles import SubtitleGenerator


@pytest.fixture
def english_words() -> list[WordTiming]:
    return [
        WordTiming(word="The", start=10.0, end=10.3),
        WordTiming(word="secret", start=10.35, end=10.8),
        WordTiming(word="to", start=10.85, end=11.0),
        WordTiming(word="viral", start=11.05, end=11.6),
        WordTiming(word="short-form", start=11.65, end=12.2),
        WordTiming(word="video", start=12.25, end=12.7),
        WordTiming(word="content", start=12.75, end=13.3),
        WordTiming(word="is", start=13.35, end=13.5),
        WordTiming(word="strong", start=13.55, end=14.0),
        WordTiming(word="hooks.", start=14.05, end=14.7),
    ]


@pytest.fixture
def hindi_words() -> list[WordTiming]:
    return [
        WordTiming(word="नमस्ते", start=5.0, end=5.8),
        WordTiming(word="दोस्तों,", start=5.85, end=6.4),
        WordTiming(word="यह", start=6.5, end=6.9),
        WordTiming(word="एक", start=6.95, end=7.3),
        WordTiming(word="शानदार", start=7.35, end=8.1),
        WordTiming(word="वीडियो", start=8.15, end=8.8),
        WordTiming(word="है.", start=8.85, end=9.4),
    ]


def test_subtitle_generator_structure_and_headers(english_words: list[WordTiming], tmp_path: Path):
    generator = SubtitleGenerator()
    out_path = tmp_path / "test.ass"

    res_path = generator.generate_ass(
        words=english_words,
        clip_start=10.0,
        clip_end=15.0,
        output_path=out_path,
        language="en",
    )

    assert res_path.exists()
    content = res_path.read_text(encoding="utf-8")

    assert "[Script Info]" in content
    assert "ScriptType: v4.00+" in content
    assert "PlayResX: 1080" in content
    assert "PlayResY: 1920" in content
    assert "[V4+ Styles]" in content
    assert "Style: Default," in content
    assert "[Events]" in content
    assert "Format: Layer, Start, End, Style" in content


def test_subtitle_generator_karaoke_tags_and_timing(
    english_words: list[WordTiming], tmp_path: Path
):
    generator = SubtitleGenerator()
    out_path = tmp_path / "test_karaoke.ass"

    # Clip start is 10.0s, so word 'The' (10.0-10.3) should have relative start 0.0s and duration ~30cs
    generator.generate_ass(
        words=english_words,
        clip_start=10.0,
        clip_end=15.0,
        output_path=out_path,
        language="en",
    )

    content = out_path.read_text(encoding="utf-8")
    lines = [line for line in content.splitlines() if line.startswith("Dialogue:")]

    assert len(lines) > 0
    # First line should start at 0:00:00.00
    assert "Dialogue: 0,0:00:00.00," in lines[0]
    # Karaoke tag format: {\k<cs>}
    assert "{\\k" in lines[0]


def test_subtitle_generator_hindi_devanagari_preservation(
    hindi_words: list[WordTiming], tmp_path: Path
):
    generator = SubtitleGenerator()
    out_path = tmp_path / "test_hindi.ass"

    generator.generate_ass(
        words=hindi_words,
        clip_start=5.0,
        clip_end=10.0,
        output_path=out_path,
        language="hi",
    )

    content = out_path.read_text(encoding="utf-8")
    # Verify Devanagari script is preserved intact
    assert "नमस्ते" in content
    assert "शानदार" in content
    assert "वीडियो" in content


def test_subtitle_generator_custom_style(english_words: list[WordTiming], tmp_path: Path):
    custom_style = SubtitleStyle(
        font_name="Montserrat",
        font_size=64,
        primary_color="&H0000FFFF",  # Cyan
        highlight_color="&H00FF00FF",  # Magenta
        bottom_margin=500,
        max_words_per_line=3,
    )
    generator = SubtitleGenerator(default_style=custom_style)
    out_path = tmp_path / "test_custom.ass"

    generator.generate_ass(
        words=english_words,
        clip_start=10.0,
        clip_end=15.0,
        output_path=out_path,
        style=custom_style,
    )

    content = out_path.read_text(encoding="utf-8")
    assert "Montserrat" in content
    assert "64" in content
    assert "500" in content  # MarginV


def test_subtitle_generator_empty_words_produces_valid_empty_script(tmp_path: Path):
    generator = SubtitleGenerator()
    out_path = tmp_path / "empty.ass"

    generator.generate_ass(
        words=[],
        clip_start=0.0,
        clip_end=10.0,
        output_path=out_path,
    )

    assert out_path.exists()
    content = out_path.read_text(encoding="utf-8")
    assert "[Events]" in content
    # No dialogue lines
    assert "Dialogue:" not in content


def test_subtitle_generator_with_copy_text(english_words: list[WordTiming], tmp_path: Path):
    generator = SubtitleGenerator()
    out_path = tmp_path / "copy_test.ass"

    generator.generate_ass(
        words=english_words,
        clip_start=10.0,
        clip_end=15.0,
        output_path=out_path,
        copy_text="When diplomacy fails this happens",
    )

    content = out_path.read_text(encoding="utf-8")
    assert "Style: POVHeadline" in content
    assert "Dialogue: 2,0:00:00.00," in content
    # Default video_top is 656, 20px above is 636
    assert "POVHeadline,,0,0,0,,{\\an2\\pos(540,636)}When diplomacy fails this happens" in content

    # Verify that the Style: POVHeadline line contains exactly 23 fields (no CSV corrupting commas in font name)
    for line in content.splitlines():
        if line.startswith("Style: POVHeadline"):
            parts = line[len("Style: "):].split(",")
            assert len(parts) == 23
            # Field 1 is Fontname, must be clean single font without CSS fallbacks
            assert parts[1] == "Arial"
            # Field 2 is Fontsize, must be integer string
            assert parts[2] == "52"
            # Field 18 is Alignment (2 = bottom-center)
            assert parts[18] == "2"
            # Field 21 is MarginV (1920 - 636 = 1284)
            assert parts[21] == "1284"


def test_subtitle_generator_with_custom_video_top_offset(english_words: list[WordTiming], tmp_path: Path):
    generator = SubtitleGenerator()
    out_path = tmp_path / "copy_custom_offset.ass"

    generator.generate_ass(
        words=english_words,
        clip_start=10.0,
        clip_end=15.0,
        output_path=out_path,
        copy_text="Custom video top test",
        video_top_offset=500.0,
    )

    content = out_path.read_text(encoding="utf-8")
    # With video_top = 500, 20px above is 480
    assert "POVHeadline,,0,0,0,,{\\an2\\pos(540,480)}Custom video top test" in content

    for line in content.splitlines():
        if line.startswith("Style: POVHeadline"):
            parts = line[len("Style: "):].split(",")
            # MarginV = 1920 - 480 = 1440
            assert parts[21] == "1440"
