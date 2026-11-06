"""Transcription Interface Port.

Declares contract for speech-to-text engines extracting word-level aligned transcripts.
"""

from abc import ABC, abstractmethod
from pathlib import Path

from julius.domain.models.transcript import TranscriptEntity


class ITranscriptionService(ABC):
    """Abstract port for speech recognition and word timestamp alignment."""

    @abstractmethod
    async def transcribe(
        self, audio_path: Path, language: str | None = None
    ) -> TranscriptEntity:
        """Transcribes an audio WAV file into a structured TranscriptEntity.

        Args:
            audio_path: Absolute path to the local 16kHz mono WAV file.
            language: Optional language ISO code hint (e.g. 'en', 'es').

        Returns:
            TranscriptEntity with word-level timings and segment text.

        Raises:
            FileNotFoundError: If audio_path does not exist.
            RuntimeError: If transcription inference fails.
        """
