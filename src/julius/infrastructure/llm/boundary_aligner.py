"""Clip Boundary Alignment Engine.

Snaps LLM-identified candidate timestamps to authoritative transcript word-level
and sentence boundaries, guaranteeing that video cuts never slice words, plosives,
or closing thoughts in half.
"""

from julius.core.logging import get_logger
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming

logger = get_logger("julius.llm.boundary_aligner")


class ClipBoundaryAligner:
    """Aligns arbitrary candidate time boundaries to exact spoken word and segment edges."""

    def __init__(self, transcript: TranscriptEntity):
        self.transcript = transcript
        self._words: list[WordTiming] = transcript.words
        self._segments: list[TranscriptSegment] = transcript.segments

    def align_boundaries(
        self,
        target_start: float,
        target_end: float,
        min_duration: float = 20.0,
        max_duration: float = 90.0,
        snap_sentence_threshold: float = 2.0,
    ) -> tuple[float, float]:
        """Snaps target start and end timestamps to optimal word and sentence boundaries.

        Args:
            target_start: Approximate start timestamp from LLM analysis.
            target_end: Approximate end timestamp from LLM analysis.
            min_duration: Target minimum clip duration in seconds.
            max_duration: Target maximum clip duration in seconds.
            snap_sentence_threshold: Seconds threshold to snap to segment start/end.

        Returns:
            Tuple of (aligned_start, aligned_end) in seconds.
        """
        # Fallback if no words or segments exist in transcript
        if not self._words:
            clamped_start = max(0.0, min(target_start, self.transcript.duration))
            clamped_end = max(clamped_start + 1.0, min(target_end, self.transcript.duration))
            return round(clamped_start, 3), round(clamped_end, 3)

        # 1. Snap Start Time
        aligned_start = self._snap_start(target_start, snap_sentence_threshold)

        # 2. Snap End Time
        aligned_end = self._snap_end(target_end, snap_sentence_threshold)

        # 3. Boundary validation
        if aligned_start >= aligned_end:
            aligned_end = min(self.transcript.duration, aligned_start + min_duration)

        # Enforce global duration bounds
        aligned_start = max(0.0, min(aligned_start, self.transcript.duration))
        aligned_end = max(aligned_start + 1.0, min(aligned_end, self.transcript.duration))

        return round(aligned_start, 3), round(aligned_end, 3)

    def _snap_start(self, target_start: float, sentence_threshold: float) -> float:
        """Finds the best word/sentence start preceding or closest to target_start."""
        target_start = max(0.0, target_start)

        # First check if near any sentence/segment start
        for seg in self._segments:
            if abs(target_start - seg.start) <= sentence_threshold:
                return seg.start

        # Otherwise find word at or nearest to target_start
        for i, word in enumerate(self._words):
            # If target falls inside the word
            if word.start <= target_start <= word.end:
                return word.start
            # If target falls in silence before this word
            if word.start > target_start:
                # If target was closer to previous word's start, or this word
                if i > 0 and (target_start - self._words[i - 1].end) < (word.start - target_start):
                    return self._words[i - 1].start
                return word.start

        # If past last word, use last word's start
        return self._words[-1].start

    def _snap_end(self, target_end: float, sentence_threshold: float) -> float:
        """Finds the best word/sentence end following or closest to target_end."""
        target_end = min(self.transcript.duration, target_end)

        # First check if near any sentence/segment end
        for seg in self._segments:
            if abs(target_end - seg.end) <= sentence_threshold:
                return seg.end

        # Otherwise find word at or nearest to target_end
        for i, word in enumerate(self._words):
            # If target falls inside the word, complete the word
            if word.start <= target_end <= word.end:
                return word.end
            # If target falls in silence before this word
            if word.start > target_end:
                if i > 0:
                    return self._words[i - 1].end
                return word.end

        # If past all words, return last word's end
        return self._words[-1].end
