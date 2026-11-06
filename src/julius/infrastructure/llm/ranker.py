"""Clip Candidate Deduplication, Ranking, and Selection Service.

Provides temporal overlap filtering, virality-based sorting, and top-N candidate
selection to ensure only distinct, high-retention clips are rendered.
"""

from julius.core.logging import get_logger
from julius.domain.models.clip import ClipCandidate

logger = get_logger("julius.llm.ranker")


class ClipRanker:
    """Ranks and deduplicates candidate video clips."""

    def __init__(self, max_overlap_ratio: float = 0.35):
        """Initializes ranker.

        Args:
            max_overlap_ratio: Maximum allowable temporal overlap ratio between two clips
                               before the lower-scoring candidate is pruned.
        """
        self.max_overlap_ratio = max_overlap_ratio

    def rank_and_deduplicate(
        self,
        candidates: list[ClipCandidate],
        max_clips: int = 5,
    ) -> list[ClipCandidate]:
        """Filters duplicates and sorts candidates by editorial retention score.

        Args:
            candidates: Raw list of aligned ClipCandidate objects.
            max_clips: Maximum number of final candidates to retain.

        Returns:
            Deduplicated, ranked list of ClipCandidate objects.
        """
        if not candidates:
            return []

        # Sort candidates initially by composite editorial score descending
        # Composite score prioritizes virality_score (1-100), broken by completeness_score (1-10)
        sorted_candidates = sorted(
            candidates,
            key=lambda c: c.virality_score * 10 + c.completeness_score,
            reverse=True,
        )

        selected: list[ClipCandidate] = []

        for candidate in sorted_candidates:
            # Check if this candidate substantially overlaps with any already selected candidate
            is_duplicate = False
            for existing in selected:
                overlap = self._compute_overlap_ratio(candidate, existing)
                if overlap > self.max_overlap_ratio:
                    is_duplicate = True
                    logger.debug(
                        "Pruning overlapping clip candidate",
                        pruned_title=candidate.title,
                        retained_title=existing.title,
                        overlap_ratio=round(overlap, 2),
                    )
                    break

            if not is_duplicate:
                selected.append(candidate)
                if len(selected) >= max_clips:
                    break

        logger.info(
            "Clip ranking and deduplication complete",
            candidates_input=len(candidates),
            candidates_selected=len(selected),
        )
        return selected

    def _compute_overlap_ratio(self, a: ClipCandidate, b: ClipCandidate) -> float:
        """Calculates overlap duration relative to the shorter clip."""
        overlap_start = max(a.start_time, b.start_time)
        overlap_end = min(a.end_time, b.end_time)
        overlap_duration = max(0.0, overlap_end - overlap_start)

        shorter_duration = min(a.duration, b.duration)
        if shorter_duration <= 0.0:
            return 0.0

        return overlap_duration / shorter_duration
