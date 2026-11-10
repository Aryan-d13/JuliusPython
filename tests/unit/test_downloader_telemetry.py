"""Unit tests for MediaDownloader dual-stream telemetry (video vs audio DASH passes)."""

import pytest
from julius.infrastructure.media.downloader import MediaDownloader


def test_downloader_stream_type_detection():
    downloader = MediaDownloader()
    # Video stream hook payload
    video_d = {
        "status": "downloading",
        "info_dict": {"vcodec": "av01.0.05M.08", "acodec": "none"},
        "downloaded_bytes": 1000,
        "total_bytes": 5000,
    }
    stream_type_v = downloader._inspect_stream_type(video_d)
    assert stream_type_v == "video"

    # Audio stream hook payload
    audio_d = {
        "status": "downloading",
        "info_dict": {"vcodec": "none", "acodec": "mp4a.40.2"},
        "downloaded_bytes": 500,
        "total_bytes": 1000,
    }
    stream_type_a = downloader._inspect_stream_type(audio_d)
    assert stream_type_a == "audio"


def test_downloader_stream_type_fallback_filename():
    downloader = MediaDownloader()
    d_f1 = {"status": "downloading", "filename": "video.f398.mp4"}
    assert downloader._inspect_stream_type(d_f1) in ("video", "unknown")

    d_f2 = {"status": "downloading", "filename": "audio.f140.m4a"}
    assert downloader._inspect_stream_type(d_f2) == "audio"


def test_downloader_progress_hook_scaling():
    downloader = MediaDownloader()
    calls = []

    def callback(fraction: float, meta: dict):
        calls.append((fraction, meta))

    hook = downloader._build_progress_hook(callback)

    # 1. Video stream at 50%
    hook({
        "status": "downloading",
        "info_dict": {"vcodec": "av01.0.05M.08", "acodec": "none"},
        "downloaded_bytes": 2500,
        "total_bytes": 5000,
        "speed": 1048576,
        "eta": 30,
    })
    assert len(calls) == 1
    frac, meta = calls[-1]
    assert pytest.approx(frac, 0.01) == 0.425  # 50% of 0.85
    assert meta["stream_type"] == "video"
    assert meta["stream_percent"] == 50.0
    assert meta["downloaded_bytes"] == 2500
    assert meta["total_bytes"] == 5000
    assert meta["speed_bps"] == 1048576
    assert meta["eta_seconds"] == 30

    # 2. Video finished -> fraction reaches 0.85
    hook({
        "status": "finished",
        "info_dict": {"vcodec": "av01.0.05M.08", "acodec": "none"},
        "downloaded_bytes": 5000,
        "total_bytes": 5000,
    })
    frac, meta = calls[-1]
    assert pytest.approx(frac, 0.01) == 0.85
    assert meta["stream_type"] == "video"
    assert meta["stream_percent"] == 100.0

    # 3. Audio stream at 50%
    hook({
        "status": "downloading",
        "info_dict": {"vcodec": "none", "acodec": "mp4a.40.2"},
        "downloaded_bytes": 500,
        "total_bytes": 1000,
        "speed": 524288,
        "eta": 10,
    })
    frac, meta = calls[-1]
    assert pytest.approx(frac, 0.01) == 0.925  # 0.85 + (50% of 0.15)
    assert meta["stream_type"] == "audio"
    assert meta["stream_percent"] == 50.0
    assert meta["downloaded_bytes"] == 500
    assert meta["total_bytes"] == 1000

    # 4. Audio finished -> fraction reaches 1.0
    hook({
        "status": "finished",
        "info_dict": {"vcodec": "none", "acodec": "mp4a.40.2"},
        "downloaded_bytes": 1000,
        "total_bytes": 1000,
    })
    frac, meta = calls[-1]
    assert frac == 1.0
    assert meta["stream_type"] == "audio"
    assert meta["stream_percent"] == 100.0
