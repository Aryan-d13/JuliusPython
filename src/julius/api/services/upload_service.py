"""Streaming Video Upload Service.

Handles multipart file uploads with chunked disk writes, file extension validation,
size limit enforcement, path traversal protection, and failure cleanup.
"""

import os
from pathlib import Path
from uuid import uuid4

import aiofiles
from fastapi import HTTPException, UploadFile, status

from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger

logger = get_logger("julius.api.upload")

CHUNK_SIZE = 64 * 1024  # 64 KB streaming chunks


class VideoUploadService:
    """Safely streams video file uploads to local scratch storage."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.upload_dir = (self.settings.temp_dir / "uploads").resolve()
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload_stream(
        self,
        upload_file: UploadFile,
        custom_job_id: str | None = None,
    ) -> tuple[str, Path]:
        """Streams an uploaded video file to disk without buffering the entire payload into RAM.

        Args:
            upload_file: FastAPI / Starlette UploadFile stream.
            custom_job_id: Optional caller-specified job identifier.

        Returns:
            Tuple of (job_id, target_path) where target_path points to the uploaded video.

        Raises:
            HTTPException 400: If filename is missing.
            HTTPException 415: If media format extension is disallowed.
            HTTPException 413: If total bytes exceed max_upload_size_bytes.
        """
        raw_filename = upload_file.filename
        if not raw_filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_FILENAME",
                        "message": "Uploaded file must have a filename.",
                    }
                },
            )

        # Sanitize filename and extract extension against path traversal
        clean_name = os.path.basename(raw_filename).strip()
        file_ext = Path(clean_name).suffix.lower()

        allowed = [ext.lower() for ext in self.settings.allowed_upload_extensions]
        if file_ext not in allowed:
            logger.warning("unsupported_upload_extension", extension=file_ext, allowed=allowed)
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={
                    "error": {
                        "code": "UNSUPPORTED_MEDIA_TYPE",
                        "message": f"Format '{file_ext}' is not supported. Allowed extensions: {', '.join(allowed)}",
                    }
                },
            )

        job_id = custom_job_id or f"job-{uuid4().hex[:12]}"
        safe_filename = f"{job_id}{file_ext}"
        target_path = (self.upload_dir / safe_filename).resolve()

        # Path traversal guard: target must strictly be inside upload_dir
        if not str(target_path).startswith(str(self.upload_dir)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {"code": "INVALID_PATH", "message": "Path traversal attempt detected."}
                },
            )

        tmp_path = target_path.with_suffix(f"{file_ext}.tmp")
        max_bytes = self.settings.max_upload_size_bytes
        total_bytes = 0

        logger.info(
            "starting_streaming_upload",
            job_id=job_id,
            filename=clean_name,
            max_mb=max_bytes // (1024 * 1024),
        )

        try:
            async with aiofiles.open(tmp_path, "wb") as out_file:
                while chunk := await upload_file.read(CHUNK_SIZE):
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        logger.warning(
                            "upload_payload_too_large",
                            job_id=job_id,
                            bytes_written=total_bytes,
                            max_bytes=max_bytes,
                        )
                        raise HTTPException(
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                            detail={
                                "error": {
                                    "code": "PAYLOAD_TOO_LARGE",
                                    "message": f"Upload exceeds maximum permitted size of {max_bytes // (1024 * 1024)} MB.",
                                }
                            },
                        )
                    await out_file.write(chunk)

            # Atomically replace temporary upload file
            if tmp_path.exists():
                tmp_path.replace(target_path)

            logger.info(
                "streaming_upload_completed",
                job_id=job_id,
                total_bytes=total_bytes,
                dest=str(target_path),
            )
            return job_id, target_path

        except Exception:
            # Clean up temporary artifact on failure
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            raise
