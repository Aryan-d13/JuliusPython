"""Unit tests for TranscriptionCache infrastructure adapter.

Enforces TDD: Tests verify cache key generation, serialization,
cache hits, cache misses, invalidation, and corrupted cache handling.
"""

from pathlib import Path

import pytest

from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)
from julius.infrastructure.audio.transcription_cache import TranscriptionCache


@pytest.fixture
def sample_transcript() -> TranscriptEntity:
    w1 = WordTiming(word="Hello", start=0.0, end=0.5, probability=0.99)
    w2 = WordTiming(word="world", start=0.5, end=1.0, probability=0.98)
    seg = TranscriptSegment(id=0, start=0.0, end=1.0, text="Hello world", words=[w1, w2])
    return TranscriptEntity(language="en", duration=1.0, segments=[seg], language_probability=0.99)


def test_cache_key_generation(tmp_path: Path):
    cache = TranscriptionCache(cache_dir=tmp_path)
    key1 = cache.compute_cache_key(
        audio_sha256="abc12345",
        model_name="large-v3-turbo",
        language="en",
        beam_size=5,
        vad_enabled=True,
    )
    key2 = cache.compute_cache_key(
        audio_sha256="abc12345",
        model_name="large-v3-turbo",
        language="en",
        beam_size=5,
        vad_enabled=True,
    )
    assert key1 == key2
    assert len(key1) == 64

    # Differing settings produce differing keys
    key3 = cache.compute_cache_key(
        audio_sha256="abc12345",
        model_name="large-v3-turbo",
        language="hi",
        beam_size=5,
        vad_enabled=True,
    )
    assert key1 != key3


def test_cache_miss_returns_none(tmp_path: Path):
    cache = TranscriptionCache(cache_dir=tmp_path)
    result = cache.get("nonexistent_key_123")
    assert result is None


def test_cache_set_and_get(tmp_path: Path, sample_transcript: TranscriptEntity):
    cache = TranscriptionCache(cache_dir=tmp_path)
    key = "test_key_001"

    path = cache.set(key, sample_transcript)
    assert path.exists()

    cached_transcript = cache.get(key)
    assert cached_transcript is not None
    assert cached_transcript.language == "en"
    assert cached_transcript.full_text == "Hello world"
    assert len(cached_transcript.segments[0].words) == 2
    assert cached_transcript.segments[0].words[0].word == "Hello"


def test_cache_handles_corrupt_file_gracefully(tmp_path: Path):
    cache = TranscriptionCache(cache_dir=tmp_path)
    key = "corrupt_key_002"
    corrupt_file = tmp_path / f"{key}.json"
    corrupt_file.write_text("CORRUPTED_JSON_DATA", encoding="utf-8")

    result = cache.get(key)
    assert result is None
    # Corrupt file should be removed
    assert not corrupt_file.exists()


def test_cache_invalidation(tmp_path: Path, sample_transcript: TranscriptEntity):
    cache = TranscriptionCache(cache_dir=tmp_path)
    key = "test_invalidation_key"
    cache.set(key, sample_transcript)
    assert cache.get(key) is not None

    deleted = cache.invalidate(key)
    assert deleted is True
    assert cache.get(key) is None
