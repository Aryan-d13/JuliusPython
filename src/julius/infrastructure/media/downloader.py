"""Media Downloader Infrastructure Adapter.

Ingests media from local disk files or remote YouTube/web URLs using yt-dlp.
Enforces format validation, file size limits, content hashing, and scratch isolation.
"""

import asyncio
import hashlib
import json
import os
import re
import shutil
import time
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yt_dlp

from julius.core.logging import get_logger
from julius.core.security import SSRFProtectionError, validate_remote_url

logger = get_logger("julius.media.downloader")


class MediaIngestionError(Exception):
    """Base exception for media acquisition failures."""


class UnsupportedFormatError(MediaIngestionError):
    """Raised when an ingested file has an invalid or unapproved media extension."""


class FileSizeLimitExceededError(MediaIngestionError):
    """Raised when media exceeds the maximum configured file size."""


class NetworkDownloadError(MediaIngestionError):
    """Raised when remote media download fails due to network or provider errors."""


ALLOWED_EXTENSIONS: set[str] = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
DEFAULT_MAX_FILE_SIZE_BYTES: int = 2 * 1024 * 1024 * 1024  # 2 GiB
DEFAULT_TIMEOUT_SECONDS: int = 300


class MediaDownloader:
    """Manages acquisition, validation, and scratch isolation of media sources."""

    def __init__(
        self,
        scratch_dir: Path = Path("./temp"),
        max_file_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        max_resolution_height: int = 480,
        cache_dir: Path | None = None,
    ):
        self.scratch_dir = Path(scratch_dir)
        self.max_file_size_bytes = max_file_size_bytes
        self.timeout_seconds = timeout_seconds
        self.max_resolution_height = max_resolution_height
        self.cache_dir = (
            Path(cache_dir).resolve()
            if cache_dir
            else (self.scratch_dir / "cache" / "media").resolve()
        )
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def canonicalize_url(url: str) -> str:
        """Extracts canonical video identifier or normalized URL to maximize cache hits."""
        clean = url.strip()
        # Canonicalize YouTube URLs (standard watch, shorts, embed, youtu.be)
        yt_match = re.search(
            r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:.*&)?v=|v/|embed/|shorts/))([a-zA-Z0-9_-]+)",
            clean,
        )
        if yt_match:
            return f"https://www.youtube.com/watch?v={yt_match.group(1)}"

        # Strip standard marketing tracking query params
        parsed = urllib.parse.urlparse(clean)
        query_params = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        filtered = [
            (k, v)
            for k, v in query_params
            if not k.lower().startswith("utm_") and k.lower() not in ("si", "fbclid", "gclid")
        ]
        clean_query = urllib.parse.urlencode(filtered)
        return urllib.parse.urlunparse(
            (parsed.scheme.lower(), parsed.netloc.lower(), parsed.path, parsed.params, clean_query, "")
        )

    def compute_url_cache_key(self, canonical_url: str) -> str:
        """Computes a deterministic SHA-256 hash for a canonical URL and resolution."""
        key_raw = f"{canonical_url}:{self.max_resolution_height}"
        return hashlib.sha256(key_raw.encode("utf-8")).hexdigest()

    def _is_url(self, source: str) -> bool:
        """Determines if the source string represents a remote HTTP/HTTPS URL."""
        return bool(re.match(r"^https?://", source.strip(), re.IGNORECASE))

    async def compute_sha256(self, path: Path) -> str:
        """Calculates SHA-256 fingerprint by streaming file in 64KB blocks."""

        def _hash():
            hasher = hashlib.sha256()
            with open(path, "rb") as f:
                while chunk := f.read(65536):
                    hasher.update(chunk)
            return hasher.hexdigest()

        return await asyncio.to_thread(_hash)

    async def ingest(
        self,
        source: str,
        job_id: str,
        progress_callback: Callable[..., None] | None = None,
    ) -> tuple[Path, str]:
        """Ingests media from a local file or web URL into a unique job scratch directory.

        Args:
            source: Local filesystem path or remote media URL.
            job_id: Unique job identifier for workspace isolation.
            progress_callback: Optional callback receiving progress fraction (0.0 to 1.0).

        Returns:
            Tuple of (Path to isolated source media, SHA-256 fingerprint string).

        Raises:
            FileNotFoundError: If a local source does not exist.
            UnsupportedFormatError: If format is not in approved whitelist.
            FileSizeLimitExceededError: If file exceeds maximum size.
            NetworkDownloadError: If remote URL fails to download.
        """
        job_scratch = self.scratch_dir / job_id
        job_scratch.mkdir(parents=True, exist_ok=True)

        try:
            if self._is_url(source):
                canonical_url = self.canonicalize_url(source)
                cache_key = self.compute_url_cache_key(canonical_url)
                cached_meta_path = self.cache_dir / f"{cache_key}.json"

                # 1. Check if valid cached copy exists
                if cached_meta_path.exists():
                    try:
                        meta = json.loads(cached_meta_path.read_text(encoding="utf-8"))
                        cached_ext = meta.get("format", "mp4")
                        cached_media = self.cache_dir / f"{cache_key}.{cached_ext}"
                        cached_sha = meta.get("sha256")

                        if cached_media.exists() and cached_media.stat().st_size > 0 and cached_sha:
                            dest_path = job_scratch / f"source.{cached_ext}"
                            try:
                                os.link(cached_media, dest_path)
                            except (OSError, AttributeError):
                                shutil.copyfile(cached_media, dest_path)

                            logger.info(
                                "Serving media from persistent download cache",
                                job_id=job_id,
                                canonical_url=canonical_url,
                                cache_key=cache_key,
                                sha256=cached_sha,
                                file_size=cached_media.stat().st_size,
                            )
                            if progress_callback:
                                try:
                                    progress_callback(
                                        1.0,
                                        {
                                            "stream_type": "cached",
                                            "downloaded_bytes": cached_media.stat().st_size,
                                            "total_bytes": cached_media.stat().st_size,
                                            "stream_percent": 100.0,
                                            "speed_str": "CACHED",
                                            "eta_str": "00:00",
                                        },
                                    )
                                except TypeError:
                                    try:
                                        progress_callback(1.0)
                                    except TypeError:
                                        progress_callback("INGESTING", 1.0)

                            return dest_path, cached_sha
                    except Exception as cache_read_err:
                        logger.warning(
                            "Corrupted media cache detected; purging entry",
                            cache_key=cache_key,
                            error=str(cache_read_err),
                        )
                        cached_meta_path.unlink(missing_ok=True)

                # 2. Cache miss: download via yt-dlp
                dest_path = await self._download_url(source, job_scratch, progress_callback)
                sha256_hash = await self.compute_sha256(dest_path)

                # 3. Store in persistent cache
                try:
                    ext = dest_path.suffix.lstrip(".") or "mp4"
                    cached_media_target = self.cache_dir / f"{cache_key}.{ext}"
                    shutil.copyfile(dest_path, cached_media_target)
                    cached_meta_path.write_text(
                        json.dumps(
                            {
                                "canonical_url": canonical_url,
                                "sha256": sha256_hash,
                                "format": ext,
                                "file_size": dest_path.stat().st_size,
                                "created_at": time.time(),
                            },
                            indent=2,
                        ),
                        encoding="utf-8",
                    )
                    logger.info(
                        "Media cached for future jobs",
                        canonical_url=canonical_url,
                        cache_key=cache_key,
                        sha256=sha256_hash,
                    )
                except Exception as cache_write_err:
                    logger.warning("Failed to save media cache", error=str(cache_write_err))

                return dest_path, sha256_hash
            else:
                dest_path = await self._ingest_local_file(source, job_scratch, progress_callback)
                sha256_hash = await self.compute_sha256(dest_path)
                logger.info("Media ingested successfully", path=str(dest_path), sha256=sha256_hash)
                return dest_path, sha256_hash

        except Exception as exc:
            # Clean up corrupted partial assets on failure
            logger.error(
                "Ingestion failed, cleaning scratch directory",
                error=str(exc),
                job_id=job_id,
            )
            if job_scratch.exists():
                shutil.rmtree(job_scratch, ignore_errors=True)
            raise

    async def _ingest_local_file(
        self,
        source_path_str: str,
        job_scratch: Path,
        progress_callback: Callable[[float], None] | None,
    ) -> Path:
        source_path = Path(source_path_str).resolve()
        if not source_path.exists():
            raise FileNotFoundError(f"Local file not found: {source_path}")

        ext = source_path.suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedFormatError(
                f"Unsupported media format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

        file_size = source_path.stat().st_size
        if file_size > self.max_file_size_bytes:
            raise FileSizeLimitExceededError(
                f"File size ({file_size} bytes) exceeds maximum allowed limit ({self.max_file_size_bytes} bytes)"
            )

        dest_file = job_scratch / f"source{ext}"

        if progress_callback:
            progress_callback(0.1)

        # Copy file to job scratch workspace asynchronously
        def _copy():
            shutil.copy2(source_path, dest_file)

        await asyncio.to_thread(_copy)

        if progress_callback:
            progress_callback(1.0)

        return dest_file

    def _inspect_stream_type(self, d: dict[str, Any]) -> str:
        """Determines if the active yt-dlp download hook payload represents video or audio stream."""
        info = d.get("info_dict") or {}
        vcodec = info.get("vcodec")
        acodec = info.get("acodec")
        if vcodec and vcodec != "none" and (not acodec or acodec == "none"):
            return "video"
        if acodec and acodec != "none" and (not vcodec or vcodec == "none"):
            return "audio"
        filename = d.get("filename") or ""
        if ".f" in filename:
            # yt-dlp format ids often have video vs audio tags
            lower_name = filename.lower()
            if "audio" in lower_name or "m4a" in lower_name:
                return "audio"
        return "video" if vcodec and vcodec != "none" else "unknown"

    def _build_progress_hook(
        self,
        progress_callback: Callable[..., None] | None,
    ) -> Callable[[dict[str, Any]], None]:
        """Constructs a yt-dlp progress hook with DASH dual-stream smoothing."""
        def _progress_hook(d: dict[str, Any]) -> None:
            if not progress_callback:
                return

            def _emit(fraction: float, meta: dict[str, Any]) -> None:
                try:
                    progress_callback(fraction, meta)
                except TypeError:
                    try:
                        progress_callback(fraction)
                    except TypeError:
                        progress_callback("INGESTING", fraction, meta)

            status = d.get("status")
            if status == "downloading":
                stream_type = self._inspect_stream_type(d)
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                raw_fraction = 0.0
                if total > 0:
                    raw_fraction = min(1.0, max(0.0, downloaded / total))
                elif d.get("fragment_count") and d.get("fragment_index"):
                    frag_count = d["fragment_count"] or 1
                    frag_index = d["fragment_index"] or 0
                    raw_fraction = min(1.0, max(0.0, frag_index / frag_count))

                if stream_type == "video":
                    fraction = raw_fraction * 0.85
                elif stream_type == "audio":
                    fraction = 0.85 + (raw_fraction * 0.15)
                else:
                    fraction = raw_fraction

                speed_val = d.get("speed")
                speed_str = (
                    f"{speed_val / (1024 * 1024):.1f} MB/s"
                    if speed_val
                    else (d.get("_speed_str", "").strip() or "")
                )
                eta_val = d.get("eta")
                eta_str = (
                    f"{int(eta_val) // 60:02d}:{int(eta_val) % 60:02d}"
                    if eta_val is not None
                    else (d.get("_eta_str", "").strip() or "")
                )

                meta = {
                    "stream_type": stream_type,
                    "downloaded_bytes": downloaded,
                    "total_bytes": total,
                    "speed_bps": speed_val,
                    "eta_seconds": eta_val,
                    "stream_percent": round(downloaded / total * 100, 1) if total else round(raw_fraction * 100, 1),
                    "speed": speed_str,
                    "eta": eta_str,
                    "speed_str": speed_str,
                    "eta_str": eta_str,
                }
                _emit(fraction, meta)

            elif status == "finished":
                stream_type = self._inspect_stream_type(d)
                total = d.get("total_bytes") or d.get("downloaded_bytes") or 0
                fraction = 0.85 if stream_type == "video" else 1.0
                meta = {
                    "stream_type": stream_type,
                    "downloaded_bytes": total,
                    "total_bytes": total,
                    "speed_bps": None,
                    "eta_seconds": 0,
                    "stream_percent": 100.0,
                    "speed": "",
                    "eta": "00:00",
                    "speed_str": "",
                    "eta_str": "00:00",
                }
                _emit(fraction, meta)

        return _progress_hook

    async def _download_url(
        self,
        url: str,
        job_scratch: Path,
        progress_callback: Callable[..., None] | None,
    ) -> Path:
        # Validate URL against SSRF policy
        try:
            validate_remote_url(url, allow_private=False)
        except SSRFProtectionError as ssrf_err:
            raise NetworkDownloadError(f"URL rejected by security policy: {ssrf_err}") from ssrf_err

        out_template = str(job_scratch / "source.%(ext)s")

        _progress_hook = self._build_progress_hook(progress_callback)

        format_spec = (
            f"bestvideo[height<={self.max_resolution_height}][ext=mp4]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={self.max_resolution_height}]+bestaudio/"
            f"best[height<={self.max_resolution_height}][ext=mp4]/"
            f"best[height<={self.max_resolution_height}]/"
            f"best"
        )

        ydl_opts = {
            "format": format_spec,
            "outtmpl": out_template,
            "max_filesize": self.max_file_size_bytes,
            "socket_timeout": max(self.timeout_seconds, 60),
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [_progress_hook],
            "merge_output_format": "mp4",
            # Resilient network retry configuration
            "retries": 15,
            "fragment_retries": 15,
            "file_access_retries": 5,
            "extractor_retries": 5,
            "continuedl": True,
            "buffersize": 1024 * 1024,
            "http_chunk_size": 10485760,
            "nocheckcertificate": True,
        }

        def _run_ydl():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                # Persist extracted video metadata for job presentation
                if info and isinstance(info, dict):
                    v_meta = {
                        "title": info.get("title"),
                        "thumbnail": info.get("thumbnail"),
                        "duration": info.get("duration"),
                        "uploader": info.get("uploader"),
                    }
                    try:
                        (job_scratch / "video_meta.json").write_text(
                            json.dumps(v_meta), encoding="utf-8"
                        )
                    except Exception:
                        pass

                filename = ydl.prepare_filename(info)
                # If merged into mp4, update target
                if not Path(filename).exists() and Path(filename).with_suffix(".mp4").exists():
                    return Path(filename).with_suffix(".mp4")
                return Path(filename)

        max_download_attempts = 4
        last_exc: Exception | None = None
        downloaded_path: Path | None = None

        for attempt in range(1, max_download_attempts + 1):
            try:
                downloaded_path = await asyncio.to_thread(_run_ydl)
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "ytdlp_download_transient_failure_retrying",
                    url=url,
                    attempt=attempt,
                    max_attempts=max_download_attempts,
                    error=str(exc),
                )
                if attempt < max_download_attempts:
                    await asyncio.sleep(min(2 ** attempt, 10))

        if last_exc is not None or downloaded_path is None:
            raise NetworkDownloadError(
                f"yt-dlp download failed after {max_download_attempts} attempts for URL '{url}': {last_exc}"
            ) from last_exc

        # Find the actual downloaded file if filename changed
        if not downloaded_path.exists():
            candidates = list(job_scratch.glob("source.*"))
            if candidates:
                downloaded_path = candidates[0]
            else:
                raise NetworkDownloadError(f"Downloaded media file not found in {job_scratch}")

        return downloaded_path
