"""Unit tests for WhisperEngine infrastructure adapter.

Enforces TDD: Tests verify model configuration, hardware detection,
word-level timestamp mapping, language configuration, and error handling.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.audio.whisper_engine import (
    CorruptedAudioError,
    EmptyAudioError,
    WhisperEngine,
)


def test_whisper_engine_defaults():
    engine = WhisperEngine()
    assert engine.model_name == "large-v3-turbo"
    assert engine.beam_size == 5
    assert engine.vad_filter is True
    assert engine.device in ("auto", "cuda", "cpu")


def test_whisper_engine_custom_config():
    engine = WhisperEngine(
        model_name="small",
        device="cpu",
        compute_type="int8",
        beam_size=3,
        vad_filter=False,
    )
    assert engine.model_name == "small"
    assert engine.device == "cpu"
    assert engine.compute_type == "int8"
    assert engine.beam_size == 3
    assert engine.vad_filter is False


@pytest.mark.asyncio
async def test_transcribe_missing_file_raises_error(tmp_path: Path):
    engine = WhisperEngine()
    missing_file = tmp_path / "ghost.wav"
    with pytest.raises(FileNotFoundError, match="Audio file not found"):
        await engine.transcribe(missing_file)


@pytest.mark.asyncio
async def test_transcribe_empty_file_raises_error(tmp_path: Path):
    engine = WhisperEngine()
    empty_file = tmp_path / "empty.wav"
    empty_file.write_bytes(b"")
    with pytest.raises(EmptyAudioError, match="Audio file is empty"):
        await engine.transcribe(empty_file)


@pytest.mark.asyncio
async def test_transcribe_corrupt_file_raises_error(tmp_path: Path):
    engine = WhisperEngine()
    corrupt_file = tmp_path / "corrupt.wav"
    corrupt_file.write_bytes(b"NOT_A_REAL_WAV_HEADER")
    with pytest.raises(CorruptedAudioError):
        await engine.transcribe(corrupt_file)


@pytest.mark.asyncio
async def test_mocked_transcription_maps_to_domain_models(tmp_path: Path):
    dummy_wav = tmp_path / "valid.wav"
    dummy_wav.write_bytes(b"RIFF" + b"\x00" * 100)

    # Mock whisper word and segment
    mock_word1 = MagicMock(word="Namaste", start=0.0, end=0.6, probability=0.98)
    mock_word2 = MagicMock(word="Julius", start=0.6, end=1.2, probability=0.95)
    mock_segment = MagicMock(
        id=0,
        start=0.0,
        end=1.2,
        text="Namaste Julius",
        words=[mock_word1, mock_word2],
    )
    mock_info = MagicMock(language="hi", language_probability=0.97, duration=1.2)

    engine = WhisperEngine(device="cpu", compute_type="int8")

    with patch.object(engine, "_load_model") as mock_load:
        mock_model = MagicMock()
        mock_model.transcribe.return_value = ([mock_segment], mock_info)
        mock_load.return_value = mock_model

        result = await engine.transcribe(dummy_wav, language="hi")

        assert isinstance(result, TranscriptEntity)
        assert result.language == "hi"
        assert result.language_probability == 0.97
        assert result.duration == 1.2
        assert len(result.segments) == 1
        assert len(result.segments[0].words) == 2
        assert result.segments[0].words[0].word == "Namaste"
        assert result.segments[0].words[0].start == 0.0
        assert result.segments[0].words[0].end == 0.6
        assert result.segments[0].words[1].word == "Julius"


def test_unload_model():
    engine = WhisperEngine()
    engine._model = MagicMock()
    assert engine.is_model_loaded is True
    engine.unload_model()
    assert engine.is_model_loaded is False
