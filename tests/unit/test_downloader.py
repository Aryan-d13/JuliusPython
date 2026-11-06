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

    with pytest.raises(
        FileSizeLimitExceededError, match="exceeds maximum allowed limit"
    ):
        await downloader.ingest(
            source=str(sample_video_path), job_id="job-oversize-001"
        )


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
