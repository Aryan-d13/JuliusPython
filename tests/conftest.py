"""Pytest fixtures for Julius automated testing suite.

Provides deterministic synthetic media files generated via FFmpeg on the fly,
guaranteeing fast, offline, and reliable integration tests.
"""

import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def sample_video_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generates a standard 2-second landscape 1280x720 video with a sine wave audio track."""
    output_dir = tmp_path_factory.mktemp("media")
    video_file = output_dir / "sample_landscape.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=2:size=1280x720:rate=30",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=1000:duration=2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        str(video_file),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert res.returncode == 0, (
        f"FFmpeg synthetic video generation failed: {res.stderr}"
    )
    assert video_file.exists()
    return video_file


@pytest.fixture(scope="session")
def sample_vertical_video_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generates a standard 2-second vertical 720x1280 video."""
    output_dir = tmp_path_factory.mktemp("media_vertical")
    video_file = output_dir / "sample_vertical.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=2:size=720x1280:rate=30",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=1000:duration=2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        str(video_file),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert res.returncode == 0, (
        f"FFmpeg synthetic vertical video generation failed: {res.stderr}"
    )
    assert video_file.exists()
    return video_file


@pytest.fixture(scope="session")
def sample_video_no_audio_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generates a 2-second video with NO audio track."""
    output_dir = tmp_path_factory.mktemp("media_silent")
    video_file = output_dir / "sample_silent.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=2:size=640x480:rate=24",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(video_file),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert res.returncode == 0, (
        f"FFmpeg synthetic silent video generation failed: {res.stderr}"
    )
    assert video_file.exists()
    return video_file
