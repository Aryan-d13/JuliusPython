"""Unit tests for Julius Domain Interfaces.

Verifies that abstract interface contracts cannot be instantiated directly
and enforce full implementation of required methods.
"""

from pathlib import Path

import pytest

from julius.domain.interfaces.analyzer import ISemanticAnalyzer
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.renderer import IRenderEngine
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.interfaces.storage import IStorageService
from julius.domain.interfaces.transcriber import ITranscriptionService
from julius.domain.models.transcript import TranscriptEntity


def test_transcription_service_interface_is_abstract():
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        ITranscriptionService()  # type: ignore[abstract]


def test_semantic_analyzer_interface_is_abstract():
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        ISemanticAnalyzer()  # type: ignore[abstract]


def test_render_engine_interface_is_abstract():
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        IRenderEngine()  # type: ignore[abstract]


def test_storage_service_interface_is_abstract():
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        IStorageService()  # type: ignore[abstract]


def test_job_repository_interface_is_abstract():
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        IJobRepository()  # type: ignore[abstract]


def test_task_queue_interface_is_abstract():
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        ITaskQueue()  # type: ignore[abstract]


class ConcreteTranscriptionMock(ITranscriptionService):
    async def transcribe(
        self, audio_path: Path, language: str | None = None
    ) -> TranscriptEntity:
        return TranscriptEntity(language=language or "en", duration=10.0, segments=[])


@pytest.mark.asyncio
async def test_concrete_implementation_fulfills_contract(tmp_path: Path):
    service = ConcreteTranscriptionMock()
    fake_audio = tmp_path / "audio.wav"
    fake_audio.write_bytes(b"dummy")
    result = await service.transcribe(fake_audio)
    assert isinstance(result, TranscriptEntity)
    assert result.duration == 10.0
