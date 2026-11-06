"""Integration tests for the complete Phase 3 Multilingual Transcription & Word Alignment subsystem.

Verifies end-to-end transcription using real audio fixtures:
- Hindi speech with Devanagari script preservation and word timestamps
- English speech with high-accuracy word-level alignment
- Persistent caching hit, timing, and force-refresh invalidation
- Explicit language override
"""

import time
from pathlib import Path

import pytest

from julius.application.use_cases.transcribe_audio import (
    TranscribeAudioUseCase,
    TranscriptionResult,
)
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.audio.transcription_cache import TranscriptionCache
from julius.infrastructure.audio.whisper_engine import WhisperEngine


@pytest.fixture(scope="module")
def fixtures_dir() -> Path:
    return Path(__file__).parent.parent / "fixtures"


@pytest.fixture(scope="module")
def hindi_audio_path(fixtures_dir: Path) -> Path:
    audio = fixtures_dir / "speech_hindi_16k.wav"
    assert audio.exists(), f"Hindi fixture not found: {audio}"
    return audio


@pytest.fixture(scope="module")
def english_audio_path(fixtures_dir: Path) -> Path:
    audio = fixtures_dir / "speech_english_16k.wav"
    assert audio.exists(), f"English fixture not found: {audio}"
    return audio


@pytest.fixture(scope="module")
def shared_engine() -> WhisperEngine:
    """Reuses the loaded Whisper model across module tests to optimize execution."""
    return WhisperEngine(model_name="large-v3-turbo", device="auto")


@pytest.mark.asyncio
async def test_hindi_transcription_pipeline(
    hindi_audio_path: Path, shared_engine: WhisperEngine, tmp_path: Path
):
    """Verifies that Hindi speech is accurately transcribed in Devanagari script with word timestamps."""
    cache = TranscriptionCache(cache_dir=tmp_path / "cache")
    use_case = TranscribeAudioUseCase(transcription_service=shared_engine, cache=cache)

    result = await use_case.execute(
        audio_path=hindi_audio_path,
        language="auto",
    )

    assert isinstance(result, TranscriptionResult)
    assert isinstance(result.transcript, TranscriptEntity)
    assert result.cached is False

    # Language verification
    assert result.transcript.language == "hi"
    assert result.transcript.language_probability is not None
    assert result.transcript.language_probability > 0.80

    # Devanagari script verification (Unicode range \u0900 to \u097F)
    has_devanagari = any("\u0900" <= char <= "\u097f" for char in result.transcript.text)
    assert has_devanagari, "Expected Hindi transcription to preserve Devanagari characters"

    # Segment and word timestamp verification
    assert len(result.transcript.segments) > 0
    assert len(result.transcript.words) > 0

    prev_end = 0.0
    for word in result.transcript.words:
        assert word.start >= 0.0
        assert word.end > word.start
        assert word.start >= prev_end - 0.25  # allow small overlap tolerance
        assert word.text.strip() != ""
        prev_end = word.end


@pytest.mark.asyncio
async def test_english_transcription_pipeline(
    english_audio_path: Path, shared_engine: WhisperEngine, tmp_path: Path
):
    """Verifies that English speech is transcribed with word-level timestamps and high accuracy."""
    cache = TranscriptionCache(cache_dir=tmp_path / "cache")
    use_case = TranscribeAudioUseCase(transcription_service=shared_engine, cache=cache)

    result = await use_case.execute(
        audio_path=english_audio_path,
        language="auto",
    )

    assert isinstance(result, TranscriptionResult)
    assert result.transcript.language == "en"
    assert result.transcript.language_probability is not None
    assert result.transcript.language_probability > 0.90

    # Content checks
    text_lower = result.transcript.text.lower()
    assert "julius" in text_lower
    assert "video" in text_lower

    # Word alignments
    assert len(result.transcript.words) >= 5
    for word in result.transcript.words:
        assert word.start >= 0.0
        assert word.end >= word.start
        if word.probability is not None:
            assert 0.0 <= word.probability <= 1.0


@pytest.mark.asyncio
async def test_transcription_cache_hit_and_force_refresh(
    english_audio_path: Path, shared_engine: WhisperEngine, tmp_path: Path
):
    """Verifies that subsequent calls hit the persistent cache, and force_refresh bypasses it."""
    cache = TranscriptionCache(cache_dir=tmp_path / "cache")
    use_case = TranscribeAudioUseCase(transcription_service=shared_engine, cache=cache)

    # 1. First run: cold cache
    res1 = await use_case.execute(audio_path=english_audio_path, language="en")
    assert res1.cached is False

    # 2. Second run: cache hit
    t0 = time.perf_counter()
    res2 = await use_case.execute(audio_path=english_audio_path, language="en")
    duration = time.perf_counter() - t0

    assert res2.cached is True
    assert duration < 0.1  # Cache retrieval should be practically instantaneous
    assert res2.transcript.text == res1.transcript.text
    assert len(res2.transcript.words) == len(res1.transcript.words)

    # 3. Third run: force refresh
    res3 = await use_case.execute(audio_path=english_audio_path, language="en", force_refresh=True)
    assert res3.cached is False
    assert res3.transcript.text == res1.transcript.text


@pytest.mark.asyncio
async def test_explicit_language_override(
    hindi_audio_path: Path, shared_engine: WhisperEngine, tmp_path: Path
):
    """Verifies explicit language parameter overrides automatic detection."""
    cache = TranscriptionCache(cache_dir=tmp_path / "cache")
    use_case = TranscribeAudioUseCase(transcription_service=shared_engine, cache=cache)

    result = await use_case.execute(
        audio_path=hindi_audio_path,
        language="hi",
        force_refresh=True,
    )
    assert result.transcript.language == "hi"
