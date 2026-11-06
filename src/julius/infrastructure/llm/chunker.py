"""Transcript Chunking Service for Long-Form Media.

Splits long video recordings into chronologically contiguous, contextually overlapping
windows aligned to sentence boundaries to ensure LLM context limits are respected
while preserving narrative continuity across chunk seams.
"""

from dataclasses import dataclass

from julius.core.logging import get_logger
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment

logger = get_logger("julius.llm.chunker")


@dataclass
class TranscriptChunk:
    """A contiguous slice of a transcript prepared for LLM evaluation."""

    chunk_index: int
    total_chunks: int
    start_time: float
    end_time: float
    segments: list[TranscriptSegment]

    @property
    def formatted_text(self) -> str:
        """Renders segments with timestamps for LLM prompt ingestion."""
        lines = []
        for seg in self.segments:
            text = seg.text.strip()
            if text:
                lines.append(f"[{seg.start:.2f}s - {seg.end:.2f}s] {text}")
        return "\n".join(lines)


class TranscriptChunker:
    """Partitions transcripts into overlapping analytical windows."""

    def __init__(
        self,
        max_chunk_duration_seconds: float = 600.0,  # 10 minutes
        overlap_seconds: float = 60.0,  # 1 minute overlap
        max_words_per_chunk: int = 2500,
    ):
        self.max_chunk_duration = max_chunk_duration_seconds
        self.overlap_seconds = overlap_seconds
        self.max_words_per_chunk = max_words_per_chunk

    def chunk_transcript(self, transcript: TranscriptEntity) -> list[TranscriptChunk]:
        """Splits transcript into overlapping chunks preserving sentence boundaries.

        Args:
            transcript: Full transcribed media entity.

        Returns:
            List of TranscriptChunk objects in chronological order.
        """
        if not transcript.segments:
            return []

        # If transcript is short enough, return as a single complete chunk
        total_words = len(transcript.words)
        if (
            transcript.duration <= self.max_chunk_duration
            and total_words <= self.max_words_per_chunk
        ):
            return [
                TranscriptChunk(
                    chunk_index=0,
                    total_chunks=1,
                    start_time=transcript.segments[0].start,
                    end_time=transcript.segments[-1].end,
                    segments=transcript.segments,
                )
            ]

        chunks_data: list[list[TranscriptSegment]] = []
        current_chunk: list[TranscriptSegment] = []
        current_words = 0
        chunk_start_time = transcript.segments[0].start

        for seg in transcript.segments:
            seg_words = len(seg.words) or len(seg.text.split())
            duration_so_far = seg.end - chunk_start_time

            # Check if adding this segment exceeds duration or word budget
            if current_chunk and (
                duration_so_far > self.max_chunk_duration
                or (current_words + seg_words) > self.max_words_per_chunk
            ):
                chunks_data.append(list(current_chunk))

                # Build overlap for next chunk: find segments starting within `overlap_seconds` from end
                overlap_cutoff = seg.start - self.overlap_seconds
                overlap_segments = [s for s in current_chunk if s.end >= overlap_cutoff]

                current_chunk = list(overlap_segments)
                current_words = sum(len(s.words) or len(s.text.split()) for s in current_chunk)
                chunk_start_time = current_chunk[0].start if current_chunk else seg.start

            current_chunk.append(seg)
            current_words += seg_words

        if current_chunk:
            chunks_data.append(current_chunk)

        total_chunks = len(chunks_data)
        result: list[TranscriptChunk] = []
        for idx, segs in enumerate(chunks_data):
            result.append(
                TranscriptChunk(
                    chunk_index=idx,
                    total_chunks=total_chunks,
                    start_time=segs[0].start,
                    end_time=segs[-1].end,
                    segments=segs,
                )
            )

        logger.debug(
            "Partitioned transcript into chunks",
            total_chunks=total_chunks,
            total_duration=transcript.duration,
        )
        return result
