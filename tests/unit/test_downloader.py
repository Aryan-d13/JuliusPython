"""Unit tests for MediaDownloader infrastructure adapter.

Enforces TDD: Tests verify local file ingestion, format whitelisting,
file size constraints, SHA-256 fingerprinting, and mocked yt-dlp URL downloads.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from julius.infrastructure.media.downloader import (
    FileSizeLimitExceededError,
    MediaDownloader,
    UnsupportedFormatError,
)


@pytest.mark.asyncio
async def test_ingest_local_valid_mp4(sample_video_path: Path, tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    downloader = MediaDownloader(scratch_dir=scratch_dir)

    progress_calls = []

    def on_progress(p: float):
        progress_calls.append(p)

    ingested_path, sha256_hash = await downloader.ingest(
        source=str(sample_video_path),
        job_id="job-local-001",
        progress_callback=on_progress,
    )

    assert ingested_path.exists()
    assert ingested_path.parent == scratch_dir / "job-local-001"
    assert len(sha256_hash) == 64  # Valid SHA-256 hex string
    assert len(progress_calls) > 0
    assert progress_calls[-1] == 1.0


@pytest.mark.asyncio
async def test_ingest_unsupported_format(tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    downloader = MediaDownloader(scratch_dir=scratch_dir)

    bad_file = tmp_path / "document.pdf"
    bad_file.write_text("dummy", encoding="utf-8")

    with pytest.raises(UnsupportedFormatError, match="Unsupported media format"):
        await downloader.ingest(source=str(bad_file), job_id="job-bad-001")


@pytest.mark.asyncio
async def test_ingest_nonexistent_local_file(tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    downloader = MediaDownloader(scratch_dir=scratch_dir)

    missing = tmp_path / "ghost.mp4"
    with pytest.raises(FileNotFoundError, match="Local file not found"):
        await downloader.ingest(source=str(missing), job_id="job-ghost-001")


@pytest.mark.asyncio
async def test_ingest_file_exceeds_size_limit(sample_video_path: Path, tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    # Set an absurdly low size limit of 100 bytes
    downloader = MediaDownloader(scratch_dir=scratch_dir, max_file_size_bytes=100)

    with pytest.raises(FileSizeLimitExceededError, match="exceeds maximum allowed limit"):
        await downloader.ingest(source=str(sample_video_path), job_id="job-oversize-001")


@pytest.mark.asyncio
async def test_compute_sha256_streaming(sample_video_path: Path, tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    downloader = MediaDownloader(scratch_dir=scratch_dir)

    hash1 = await downloader.compute_sha256(sample_video_path)
    hash2 = await downloader.compute_sha256(sample_video_path)
    assert hash1 == hash2
    assert len(hash1) == 64


@pytest.mark.asyncio
async def test_ingest_youtube_url_mocked(tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    downloader = MediaDownloader(scratch_dir=scratch_dir)

    fake_downloaded_file = scratch_dir / "job-yt-001" / "source.mp4"

    def mock_extract_info(url, download=True):
        fake_downloaded_file.parent.mkdir(parents=True, exist_ok=True)
        fake_downloaded_file.write_bytes(b"FAKE_DOWNLOADED_VIDEO_DATA")
        return {
            "id": "mock123",
            "title": "Mock Video",
            "duration": 60,
            "_filename": str(fake_downloaded_file),
        }

    with patch("yt_dlp.YoutubeDL") as MockYDL:
        instance = MockYDL.return_value
        instance.__enter__.return_value = instance
        instance.extract_info.side_effect = mock_extract_info

        path, sha = await downloader.ingest(
            source="https://www.youtube.com/watch?v=mock123",
            job_id="job-yt-001",
        )

        assert path == fake_downloaded_file
        assert path.exists()
        assert len(sha) == 64
        instance.extract_info.assert_called_once()


def test_canonicalize_url():
    # YouTube watch URLs
    url1 = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert MediaDownloader.canonicalize_url(url1) == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    # YouTube share shortlink with tracking
    url2 = "https://youtu.be/dQw4w9WgXcQ?si=extra_tracking_token"
    assert MediaDownloader.canonicalize_url(url2) == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    # YouTube shorts
    url3 = "https://youtube.com/shorts/dQw4w9WgXcQ"
    assert MediaDownloader.canonicalize_url(url3) == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    # Generic URL stripping marketing tracking
    url4 = "https://example.com/video.mp4?utm_source=twitter&si=123&keep=true"
    assert MediaDownloader.canonicalize_url(url4) == "https://example.com/video.mp4?keep=true"


@pytest.mark.asyncio
async def test_ingest_youtube_url_caching_hit(tmp_path: Path):
    scratch_dir = tmp_path / "scratch"
    downloader = MediaDownloader(scratch_dir=scratch_dir)

    def mock_extract_info(url, download=True):
        f = scratch_dir / "job-yt-first" / "source.mp4"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"CACHED_VIDEO_PAYLOAD_TEST")
        return {
            "id": "cached123",
            "title": "Cached Video",
            "duration": 45,
            "_filename": str(f),
        }

    with patch("yt_dlp.YoutubeDL") as MockYDL:
        instance = MockYDL.return_value
        instance.__enter__.return_value = instance
        instance.extract_info.side_effect = mock_extract_info

        # 1. First ingest (Cache Miss -> Downloads and caches)
        path1, sha1 = await downloader.ingest(
            source="https://www.youtube.com/watch?v=cached123",
            job_id="job-yt-first",
        )
        assert path1.exists()
        assert instance.extract_info.call_count == 1

        # 2. Second ingest with different job_id and tracking param (Cache Hit!)
        cached_progress = []
        path2, sha2 = await downloader.ingest(
            source="https://youtu.be/cached123?si=share_tracking_param",
            job_id="job-yt-second",
            progress_callback=lambda p, m=None: cached_progress.append(p),
        )
        assert path2.exists()
        assert path2 != path1
        assert path2.parent == scratch_dir / "job-yt-second"
        assert sha2 == sha1
        assert path2.read_bytes() == b"CACHED_VIDEO_PAYLOAD_TEST"

        # Crucial check: extract_info was NOT called again on cache hit!
        assert instance.extract_info.call_count == 1
        assert len(cached_progress) > 0
        assert cached_progress[-1] == 1.0
