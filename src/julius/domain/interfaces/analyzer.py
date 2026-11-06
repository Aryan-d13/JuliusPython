"""Semantic Analysis Interface Port.

Declares contract for LLM-based narrative analysis and viral clip discovery.
"""

from abc import ABC, abstractmethod

from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import TranscriptEntity


class ISemanticAnalyzer(ABC):
    """Abstract port for semantic transcript analysis and viral clip selection."""

    @abstractmethod
    async def extract_viral_clips(
        self,
        job_id: str,
        transcript: TranscriptEntity,
        max_clips: int = 5,
        min_duration_seconds: float = 25.0,
        max_duration_seconds: float = 75.0,
    ) -> list[ClipCandidate]:
        """Analyzes a full transcript to extract coherent viral short-form clips.

        Args:
            job_id: The job identifier requesting analysis.
            transcript: The complete timestamped transcript.
            max_clips: Maximum number of clip candidates to return.
            min_duration_seconds: Minimum clip duration constraint.
            max_duration_seconds: Maximum clip duration constraint.

        Returns:
            List of ClipCandidate objects with hook sentences and virality scores.

        Raises:
            ValueError: If transcript is empty or invalid.
            RuntimeError: If LLM service is unreachable or schema validation fails.
        """
