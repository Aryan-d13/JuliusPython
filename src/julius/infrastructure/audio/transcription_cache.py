"""Transcription Persistent Cache Adapter.

Provides disk-persisted caching of transcriptions indexed by cryptographic
audio content hash, model identity, language, and decoding parameters.
"""

import hashlib
import json
from pathlib import Path

from julius.core.logging import get_logger
from julius.domain.models.transcript import TranscriptEntity

logger = get_logger("julius.audio.transcription_cache")


class TranscriptionCache:
    """Manages persistent caching of speech recognition transcripts."""

    def __init__(self, cache_dir: Path):
        self.cache_dir = Path(cache_dir).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def compute_cache_key(
        self,
        audio_sha256: str,
        model_name: str,
        language: str | None = None,
        beam_size: int = 5,
        vad_enabled: bool = True,
    ) -> str:
        """Calculates a deterministic SHA-256 cache key from audio hash and parameters."""
        lang_str = (language or "auto").strip().lower()
        key_raw = f"{audio_sha256}:{model_name}:{lang_str}:{beam_size}:{vad_enabled}"
        return hashlib.sha256(key_raw.encode("utf-8")).hexdigest()

    def get(self, cache_key: str) -> TranscriptEntity | None:
        """Retrieves a cached TranscriptEntity if present and uncorrupted."""
        cache_file = self.cache_dir / f"{cache_key}.json"
        if not cache_file.exists():
            return None

        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            transcript = TranscriptEntity.model_validate(data)
            logger.debug("Transcription cache hit", cache_key=cache_key)
            return transcript
        except (json.JSONDecodeError, OSError, ValueError, KeyError) as exc:
            logger.warning(
                "Corrupted transcription cache detected; purging",
                cache_key=cache_key,
                error=str(exc),
            )
            cache_file.unlink(missing_ok=True)
            return None

    def set(self, cache_key: str, transcript: TranscriptEntity) -> Path:
        """Serializes and writes a TranscriptEntity to the persistent cache."""
        cache_file = self.cache_dir / f"{cache_key}.json"
        data_json = transcript.model_dump_json(indent=2)
        cache_file.write_text(data_json, encoding="utf-8")
        logger.debug("Transcription cached successfully", cache_key=cache_key, path=str(cache_file))
        return cache_file

    def invalidate(self, cache_key: str) -> bool:
        """Removes a cached transcription from disk."""
        cache_file = self.cache_dir / f"{cache_key}.json"
        if cache_file.exists():
            cache_file.unlink(missing_ok=True)
            logger.debug("Transcription cache invalidated", cache_key=cache_key)
            return True
        return False
