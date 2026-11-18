"""Unit tests for S3 / Cloudflare R2 storage adapter."""

from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from julius.config.settings import Settings
from julius.infrastructure.storage.s3_storage import S3StorageAdapter


def test_s3_storage_url_generation():
    """Verifies that public CDN URL or presigned URL is returned correctly."""
    # 1. With Public CDN URL configured (e.g. Cloudflare R2 custom domain)
    settings_cdn = Settings(
        storage_backend="s3",
        s3_endpoint_url="https://fake-account.r2.cloudflarestorage.com",
        s3_access_key_id="fake_key",
        s3_secret_access_key="fake_secret",
        s3_bucket_name="julius-media",
        s3_public_cdn_url="https://cdn.julius.video",
    )
    with patch("boto3.client") as mock_boto:
        adapter = S3StorageAdapter(settings=settings_cdn)
        url = adapter.get_url("jobs/job123/clips/clip1.mp4")
        assert url == "https://cdn.julius.video/jobs/job123/clips/clip1.mp4"

    # 2. Without Public CDN URL (falls back to presigned URL)
    settings_presigned = Settings(
        storage_backend="s3",
        s3_endpoint_url="https://fake-account.r2.cloudflarestorage.com",
        s3_access_key_id="fake_key",
        s3_secret_access_key="fake_secret",
        s3_bucket_name="julius-media",
        s3_public_cdn_url=None,
    )
    with patch("boto3.client") as mock_boto:
        mock_instance = MagicMock()
        mock_instance.generate_presigned_url.return_value = "https://r2.storage/signed-clip.mp4"
        mock_boto.return_value = mock_instance

        adapter = S3StorageAdapter(settings=settings_presigned)
        url = adapter.get_url("jobs/job123/clips/clip1.mp4")
        assert url == "https://r2.storage/signed-clip.mp4"
        mock_instance.generate_presigned_url.assert_called_once()


def test_s3_upload_file_calls_boto3(tmp_path: Path):
    """Verifies upload_file validates local file and calls upload_file on S3 client."""
    test_file = tmp_path / "test_clip.mp4"
    test_file.write_bytes(b"dummy video data")

    settings = Settings(
        storage_backend="s3",
        s3_endpoint_url="https://fake-account.r2.cloudflarestorage.com",
        s3_access_key_id="fake_key",
        s3_secret_access_key="fake_secret",
        s3_bucket_name="julius-media",
        s3_public_cdn_url="https://cdn.julius.video",
    )

    with patch("boto3.client") as mock_boto:
        mock_instance = MagicMock()
        mock_boto.return_value = mock_instance

        adapter = S3StorageAdapter(settings=settings)
        res_url = adapter.upload_file(test_file, "jobs/1/clip.mp4", content_type="video/mp4")

        assert res_url == "https://cdn.julius.video/jobs/1/clip.mp4"
        mock_instance.upload_file.assert_called_once_with(
            Filename=str(test_file),
            Bucket="julius-media",
            Key="jobs/1/clip.mp4",
            ExtraArgs={"ContentType": "video/mp4"},
        )
