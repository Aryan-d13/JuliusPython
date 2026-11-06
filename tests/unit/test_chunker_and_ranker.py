"""Unit tests for TranscriptChunker and ClipRanker."""

from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment
from julius.infrastructure.llm.chunker import TranscriptChunker
from julius.infrastructure.llm.ranker import ClipRanker


def test_chunker_short_transcript_returns_single_chunk():
    """Short transcripts under chunk limit should not be subdivided."""
    segments = [
        TranscriptSegment(id=0, start=0.0, end=15.0, text="First introductory thought.", words=[]),
        TranscriptSegment(
            id=1, start=15.5, end=35.0, text="Second elaborative sentence.", words=[]
        ),
    ]
    transcript = TranscriptEntity(duration=35.0, segments=segments)
    chunker = TranscriptChunker(max_chunk_duration_seconds=300.0)

    chunks = chunker.chunk_transcript(transcript)
    assert len(chunks) == 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].total_chunks == 1
    assert len(chunks[0].segments) == 2
    assert "First introductory thought" in chunks[0].formatted_text


def test_chunker_long_transcript_produces_overlapping_chunks():
    """Long transcripts exceeding chunk duration should be sliced with overlap."""
    segments = []
    # Create 20 segments of 30s each = 600s total
    for i in range(20):
        start = i * 30.0
        end = start + 28.0
        segments.append(
            TranscriptSegment(
                id=i,
                start=start,
                end=end,
                text=f"This is segment number {i} discussing high-retention video strategies.",
                words=[],
            )
        )
    transcript = TranscriptEntity(duration=600.0, segments=segments)

    # Max chunk 120s with 40s overlap
    chunker = TranscriptChunker(max_chunk_duration_seconds=120.0, overlap_seconds=40.0)
    chunks = chunker.chunk_transcript(transcript)

    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.total_chunks == len(chunks)
        assert len(chunk.segments) > 0

    # Verify overlap exists between consecutive chunks
    c0_segs = {s.id for s in chunks[0].segments}
    c1_segs = {s.id for s in chunks[1].segments}
    shared_segs = c0_segs.intersection(c1_segs)
    assert len(shared_segs) > 0, "Expected overlap between consecutive chunks"


def test_chunker_empty_transcript_returns_empty_list():
    transcript = TranscriptEntity(duration=0.0, segments=[])
    chunker = TranscriptChunker()
    assert chunker.chunk_transcript(transcript) == []


def test_ranker_deduplicates_overlapping_clips():
    """Candidate clips with high temporal overlap should be pruned, keeping higher scoring one."""
    ranker = ClipRanker(max_overlap_ratio=0.30)

    clip_high = ClipCandidate(
        id="c1",
        job_id="job-1",
        start_time=10.0,
        end_time=45.0,
        title="High Scoring Masterclass",
        hook="Opening curiosity hook",
        virality_score=95,
        completeness_score=9,
        rationale="Superior retention and hook",
    )
    # Substantially overlaps with c1 (start=12.0, end=42.0)
    clip_lower = ClipCandidate(
        id="c2",
        job_id="job-1",
        start_time=12.0,
        end_time=42.0,
        title="Lower Scoring Duplicate",
        hook="Slightly weaker hook",
        virality_score=75,
        completeness_score=7,
        rationale="Overlapping segment",
    )
    # Distinct non-overlapping clip (start=60.0, end=95.0)
    clip_distinct = ClipCandidate(
        id="c3",
        job_id="job-1",
        start_time=60.0,
        end_time=95.0,
        title="Completely Distinct Second Topic",
        hook="Another hook",
        virality_score=88,
        completeness_score=8,
        rationale="Completely independent",
    )

    results = ranker.rank_and_deduplicate([clip_lower, clip_high, clip_distinct], max_clips=5)

    assert len(results) == 2
    titles = [c.title for c in results]
    assert "High Scoring Masterclass" in titles
    assert "Completely Distinct Second Topic" in titles
    assert "Lower Scoring Duplicate" not in titles
    assert results[0].virality_score >= results[1].virality_score


def test_ranker_respects_max_clips_limit():
    ranker = ClipRanker()
    clips = [
        ClipCandidate(
            id=f"c-{i}",
            job_id="job-1",
            start_time=float(i * 60),
            end_time=float(i * 60 + 40),
            title=f"Non-overlapping Clip {i}",
            hook="Hook text",
            virality_score=80 + i,
            rationale="Rationale",
        )
        for i in range(10)
    ]

    selected = ranker.rank_and_deduplicate(clips, max_clips=3)
    assert len(selected) == 3
    # Top 3 highest scores
    assert selected[0].virality_score == 89
    assert selected[1].virality_score == 88
    assert selected[2].virality_score == 87
