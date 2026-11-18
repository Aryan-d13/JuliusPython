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
        lead_in_buffer: float = 0.08,
        lead_out_buffer: float = 0.12,
    ) -> tuple[float, float]:
        """Snaps target start and end timestamps to optimal word and sentence boundaries.

        Args:
            target_start: Approximate start timestamp from LLM analysis.
            target_end: Approximate end timestamp from LLM analysis.
            min_duration: Target minimum clip duration in seconds.
            max_duration: Target maximum clip duration in seconds.
            snap_sentence_threshold: Seconds threshold to snap to segment start/end.
            lead_in_buffer: Desired acoustic lead-in buffer in seconds to protect initial word plosives.
            lead_out_buffer: Desired acoustic lead-out buffer in seconds for natural vocal decay.

        Returns:
            Tuple of (aligned_start, aligned_end) in seconds.
        """
        # Fallback if no words or segments exist in transcript
        if not self._words:
            clamped_start = max(0.0, min(target_start, self.transcript.duration))
            clamped_end = max(clamped_start + 1.0, min(target_end, self.transcript.duration))
            return round(clamped_start, 3), round(clamped_end, 3)

        # 1. Snap Start Time with acoustic lead-in
        aligned_start = self._snap_start(
            target_start, snap_sentence_threshold, lead_in=lead_in_buffer
        )

        # 2. Snap End Time with acoustic lead-out
        aligned_end = self._snap_end(
            target_end, snap_sentence_threshold, lead_out=lead_out_buffer
        )

        # 3. Boundary validation
        if aligned_start >= aligned_end:
            aligned_end = min(self.transcript.duration, aligned_start + min_duration)

        # Enforce global duration bounds
        aligned_start = max(0.0, min(aligned_start, self.transcript.duration))
        aligned_end = max(aligned_start + 1.0, min(aligned_end, self.transcript.duration))

        return round(aligned_start, 3), round(aligned_end, 3)

    def _snap_start(
        self,
        target_start: float,
        sentence_threshold: float,
        lead_in: float = 0.08,
    ) -> float:
        """Finds the best word/sentence start for target_start with acoustic lead-in."""
        target_start = max(0.0, target_start)

        snapped_start: float | None = None

        # 1. Check if closest segment/sentence start is within sentence_threshold (true minimum distance)
        if self._segments:
            best_seg = min(self._segments, key=lambda seg: abs(target_start - seg.start))
            if abs(target_start - best_seg.start) <= sentence_threshold:
                snapped_start = best_seg.start

        # 2. If not snapped to a segment start, snap to word boundary
        if snapped_start is None:
            if not self._words:
                snapped_start = target_start
            elif target_start <= self._words[0].start:
                snapped_start = self._words[0].start
            elif target_start >= self._words[-1].end:
                snapped_start = self._words[-1].start
            else:
                for word in self._words:
                    # If target falls inside the word, snap to word start
                    if word.start <= target_start <= word.end:
                        snapped_start = word.start
                        break
                    # If target falls in silence before this word, snap to this upcoming word
                    # (Never snap backwards to previous word start which pulls in dead syllables)
                    if word.start > target_start:
                        snapped_start = word.start
                        break

        if snapped_start is None:
            snapped_start = self._words[-1].start if self._words else target_start

        # 3. Apply acoustic lead-in buffer to protect word plosives and breath onset.
        # Find preceding word end to avoid overlapping prior speech.
        prev_word_end = 0.0
        for w in self._words:
            if w.end <= snapped_start:
                if w.end > prev_word_end:
                    prev_word_end = w.end
            else:
                break

        gap = max(0.0, snapped_start - prev_word_end)
        safe_lead_in = min(lead_in, gap * 0.8 if gap > 0 else 0.0)
        buffered_start = max(0.0, snapped_start - safe_lead_in)

        return buffered_start

    def _snap_end(
        self,
        target_end: float,
        sentence_threshold: float,
        lead_out: float = 0.12,
    ) -> float:
        """Finds the best word/sentence end following or closest to target_end with acoustic decay."""
        target_end = min(self.transcript.duration, target_end)

        snapped_end: float | None = None

        # 1. Check if closest segment/sentence end is within sentence_threshold (true minimum distance)
        if self._segments:
            best_seg = min(self._segments, key=lambda seg: abs(target_end - seg.end))
            if abs(target_end - best_seg.end) <= sentence_threshold:
                snapped_end = best_seg.end

        # 2. Check for sentence-ending punctuation near target_end (within 2.5s)
        if snapped_end is None and self._words:
            punct_chars = {".", "!", "?", "।"}
            punct_words = [
                w for w in self._words
                if any(w.word.endswith(p) for p in punct_chars) and abs(target_end - w.end) <= 2.5
            ]
            if punct_words:
                best_punct_word = min(punct_words, key=lambda w: abs(target_end - w.end))
                snapped_end = best_punct_word.end

        # 3. Otherwise find word at or nearest to target_end
        if snapped_end is None:
            if not self._words:
                snapped_end = target_end
            elif target_end <= self._words[0].start:
                snapped_end = self._words[0].end
            elif target_end >= self._words[-1].end:
                snapped_end = self._words[-1].end
            else:
                for i, word in enumerate(self._words):
                    # If target falls inside the word, complete the word
                    if word.start <= target_end <= word.end:
                        snapped_end = word.end
                        break
                    # If target falls in silence before this word, complete the preceding word
                    if word.start > target_end:
                        if i > 0:
                            snapped_end = self._words[i - 1].end
                        else:
                            snapped_end = word.end
                        break

        if snapped_end is None:
            snapped_end = self._words[-1].end if self._words else target_end

        # 4. Apply acoustic lead-out buffer for natural vocal resonance and decay.
        # Find next spoken word start after snapped_end to avoid clipping into upcoming speech.
        next_word_start = self.transcript.duration
        for w in self._words:
            if w.start >= snapped_end:
                next_word_start = w.start
                break

        gap = max(0.0, next_word_start - snapped_end)
        safe_lead_out = min(lead_out, gap * 0.8 if gap > 0 else 0.0)
        buffered_end = min(self.transcript.duration, snapped_end + safe_lead_out)

        return buffered_end
