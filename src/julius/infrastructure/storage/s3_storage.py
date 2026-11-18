"""S3 / Cloudflare R2 Cloud Object Storage Adapter.

Provides high-performance, asynchronous-friendly object storage for:
- Uploading rendered video clips and thumbnails.
- Generating public CDN / presigned streaming URLs.
- Deleting stored assets when jobs are removed.
Works seamlessly with Cloudflare R2, AWS S3, MinIO, or Azure Blob (via S3 gateway).
"""

import time
from pathlib import Path
import boto3
from botocore.config import Config

from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger

logger = get_logger(__name__)


class S3StorageAdapter:
    """S3-compatible object storage provider (optimized for Cloudflare R2 and AWS S3)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.bucket_name = self.settings.s3_bucket_name
        self.public_cdn_url = (self.settings.s3_public_cdn_url or "").rstrip("/")

        client_kwargs = {
            "service_name": "s3",
            "region_name": self.settings.s3_region_name or "auto",
            "aws_access_key_id": self.settings.s3_access_key_id,
            "aws_secret_access_key": self.settings.s3_secret_access_key,
            "config": Config(
                signature_version="s3v4",
                connect_timeout=20,
                read_timeout=60,
                retries={"max_attempts": 5, "mode": "adaptive"},
            ),
        }
        if self.settings.s3_endpoint_url:
            client_kwargs["endpoint_url"] = self.settings.s3_endpoint_url

        self._s3 = boto3.client(**client_kwargs)

    def upload_file(
        self,
        local_path: Path | str,
        object_key: str,
        content_type: str = "video/mp4",
    ) -> str:
        """Uploads a local file to S3/R2 with retry backoff and returns public CDN URL or presigned URL."""
        path = Path(local_path)
        if not path.is_file():
            raise FileNotFoundError(f"Cannot upload non-existent file: {path}")

        extra_args = {"ContentType": content_type}
        max_attempts = 4
        last_exc: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            try:
                self._s3.upload_file(
                    Filename=str(path),
                    Bucket=self.bucket_name,
                    Key=object_key,
                    ExtraArgs=extra_args,
                )
                logger.info("s3_file_uploaded", bucket=self.bucket_name, key=object_key, attempt=attempt)
                return self.get_url(object_key)
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "s3_upload_transient_failure_retrying",
                    bucket=self.bucket_name,
                    key=object_key,
                    attempt=attempt,
                    max_attempts=max_attempts,
                    error=str(exc),
                )
                if attempt < max_attempts:
                    time.sleep(min(2 ** attempt, 10))

        if last_exc is not None:
            raise last_exc
        return self.get_url(object_key)

    def get_url(self, object_key: str, expires_in: int = 3600) -> str:
        """Returns direct public CDN URL if configured, otherwise presigned S3 URL."""
        if self.public_cdn_url:
            return f"{self.public_cdn_url}/{object_key.lstrip('/')}"

        return self._s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": object_key},
            ExpiresIn=expires_in,
        )

    def delete_file(self, object_key: str) -> None:
        """Deletes an object from S3/R2."""
        try:
            self._s3.delete_object(Bucket=self.bucket_name, Key=object_key)
            logger.info("s3_file_deleted", bucket=self.bucket_name, key=object_key)
        except Exception as exc:
            logger.warning("s3_file_delete_failed", key=object_key, error=str(exc))

    def delete_job_assets(self, job_id: str) -> int:
        """Deletes all objects stored under jobs/{job_id}/ in Cloudflare R2 / S3."""
        prefix = f"jobs/{job_id}/"
        deleted_count = 0
        try:
            paginator = self._s3.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self.bucket_name, Prefix=prefix):
                items = [{"Key": obj["Key"]} for obj in page.get("Contents", [])]
                if items:
                    self._s3.delete_objects(Bucket=self.bucket_name, Delete={"Objects": items})
                    deleted_count += len(items)
            logger.info("s3_job_assets_deleted", bucket=self.bucket_name, job_id=job_id, count=deleted_count)
        except Exception as exc:
            logger.warning("s3_delete_job_assets_failed", job_id=job_id, error=str(exc))
        return deleted_count
