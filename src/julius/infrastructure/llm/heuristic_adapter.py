"""Offline Heuristic Semantic Analyzer Adapter.

Provides deterministic, offline clip discovery based on word cadence, speech density,
and pause pacing when cloud LLM providers are unavailable, unconfigured, or rate-limited.
"""

from uuid import uuid4

from julius.core.logging import get_logger
from julius.domain.interfaces.analyzer import ISemanticAnalyzer
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.llm.boundary_aligner import ClipBoundaryAligner

logger = get_logger("julius.llm.heuristic")


class HeuristicSemanticAdapter(ISemanticAnalyzer):
    """Offline heuristic analyzer discovering candidates based on speech density and boundaries."""

    def __init__(self, model_name: str = "heuristic-density-v1") -> None:
        self.model_name = model_name

    async def extract_viral_clips(
        self,
        job_id: str,
        transcript: TranscriptEntity,
        max_clips: int = 5,
        min_duration_seconds: float = 25.0,
        max_duration_seconds: float = 75.0,
    ) -> list[ClipCandidate]:
        """Discovers candidate segments using speech density windows."""
        if not transcript.words and not transcript.segments:
            logger.info(
                "Transcript has no words or segments; returning zero candidates", job_id=job_id
            )
            return []

        words = transcript.words
        if len(words) < 5:
            # Not enough spoken words to construct a valid clip
            return []

        aligner = ClipBoundaryAligner(transcript)
        total_duration = transcript.duration or (words[-1].end if words else 0.0)
        target_span = (min_duration_seconds + max_duration_seconds) / 2.0

        if total_duration < min_duration_seconds:
            # Video is shorter than min duration
            start = 0.0
            end = total_duration
            hook = " ".join(w.word for w in words[:10])
            return [
                ClipCandidate(
                    id=f"clip-{uuid4().hex[:8]}",
                    job_id=job_id,
                    start_time=start,
                    end_time=end,
                    duration=round(end - start, 2),
                    title="Key Highlight",
                    hook=hook,
                    virality_score=75,
                    rationale="Extracted via offline speech density heuristics.",
                    category="education",
                    language=transcript.language or "en",
                )
            ]

        # Slide a window across the transcript to find regions of highest speech density
        step = max(5.0, target_span / 3.0)
        windows: list[dict] = []
        curr_start = 0.0

        while curr_start + min_duration_seconds <= total_duration:
            curr_end = min(total_duration, curr_start + target_span)
            span_words = [w for w in words if curr_start <= w.start < curr_end]
            if len(span_words) >= 10:
                words_per_sec = len(span_words) / max(1.0, curr_end - curr_start)
                windows.append(
                    {
                        "start": curr_start,
                        "end": curr_end,
                        "word_count": len(span_words),
                        "density": words_per_sec,
                        "first_words": " ".join(w.word for w in span_words[:8]),
                    }
                )
            curr_start += step

        # Sort windows by speech density descending
        windows.sort(key=lambda x: x["density"], reverse=True)

        selected: list[ClipCandidate] = []
        for win in windows:
            if len(selected) >= max_clips:
                break

            # Align to exact word/sentence boundaries
            aligned_start, aligned_end = aligner.align_boundaries(
                target_start=win["start"],
                target_end=win["end"],
                min_duration=min_duration_seconds,
                max_duration=max_duration_seconds,
            )

            # Avoid heavy overlap with already selected clips (>50% overlap)
            overlap = False
            for prev in selected:
                overlap_start = max(aligned_start, prev.start_time)
                overlap_end = min(aligned_end, prev.end_time)
                if overlap_end > overlap_start:
                    overlap_dur = overlap_end - overlap_start
                    if overlap_dur / (aligned_end - aligned_start) > 0.5:
                        overlap = True
                        break

            if overlap:
                continue

            hook = win["first_words"] or "Spoken Highlight"
            # Virality score based on density (normalized to 60-92)
            density_score = min(92, max(60, int(win["density"] * 25)))

            selected.append(
                ClipCandidate(
                    id=f"clip-{uuid4().hex[:8]}",
                    job_id=job_id,
                    start_time=aligned_start,
                    end_time=aligned_end,
                    duration=round(aligned_end - aligned_start, 2),
                    title=f"Highlight: {hook[:30]}...",
                    hook=hook,
                    pov_en=" ".join(hook.split()[:6]) or "Key moment from video",
                    pov_hi=" ".join(hook.split()[:6]) or "मुख्य वीडियो अंश",
                    virality_score=density_score,
                    rationale="Discovered via offline speech density & pacing analysis.",
                    category="highlight",
                    language=transcript.language or "en",
                )
            )

        return selected
