"""Unit tests for ClipBoundaryAligner.

Verifies intelligent timestamp snapping to sentence and word boundaries,
ensuring video cuts never slice words or plosives in half.
"""

import pytest

from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)
from julius.infrastructure.llm.boundary_aligner import ClipBoundaryAligner


@pytest.fixture
def sample_transcript() -> TranscriptEntity:
    """Creates a realistic 60-second mock transcript with words and segments."""
    segments = [
        TranscriptSegment(
            id=0,
            start=0.5,
            end=10.2,
            text="Welcome to this comprehensive tutorial on artificial intelligence.",
            words=[
                WordTiming(word="Welcome", start=0.5, end=1.0),
                WordTiming(word="to", start=1.05, end=1.2),
                WordTiming(word="this", start=1.25, end=1.5),
                WordTiming(word="comprehensive", start=1.6, end=2.4),
                WordTiming(word="tutorial", start=2.5, end=3.1),
                WordTiming(word="on", start=3.15, end=3.3),
                WordTiming(word="artificial", start=3.4, end=4.1),
                WordTiming(word="intelligence.", start=4.2, end=5.2),
            ],
        ),
        TranscriptSegment(
            id=1,
            start=11.0,
            end=25.0,
            text="Today we are building an autonomous video generation engine from scratch.",
            words=[
                WordTiming(word="Today", start=11.0, end=11.5),
                WordTiming(word="we", start=11.6, end=11.8),
                WordTiming(word="are", start=11.85, end=12.0),
                WordTiming(word="building", start=12.1, end=12.7),
                WordTiming(word="an", start=12.75, end=12.9),
                WordTiming(word="autonomous", start=13.0, end=13.8),
                WordTiming(word="video", start=13.9, end=14.3),
                WordTiming(word="generation", start=14.4, end=15.1),
                WordTiming(word="engine", start=15.2, end=15.7),
                WordTiming(word="from", start=15.8, end=16.0),
                WordTiming(word="scratch.", start=16.1, end=16.8),
            ],
        ),
        TranscriptSegment(
            id=2,
            start=26.0,
            end=45.0,
            text="The key to high retention is opening with an irresistible narrative hook.",
            words=[
                WordTiming(word="The", start=26.0, end=26.2),
                WordTiming(word="key", start=26.25, end=26.6),
                WordTiming(word="to", start=26.65, end=26.8),
                WordTiming(word="high", start=26.9, end=27.2),
                WordTiming(word="retention", start=27.3, end=28.0),
                WordTiming(word="is", start=28.1, end=28.3),
                WordTiming(word="opening", start=28.4, end=28.9),
                WordTiming(word="with", start=29.0, end=29.2),
                WordTiming(word="an", start=29.25, end=29.4),
                WordTiming(word="irresistible", start=29.5, end=30.4),
                WordTiming(word="narrative", start=30.5, end=31.1),
                WordTiming(word="hook.", start=31.2, end=31.8),
            ],
        ),
    ]
    return TranscriptEntity(
        language="en",
        language_probability=0.99,
        duration=50.0,
        segments=segments,
    )


def test_aligner_snaps_mid_word_start_to_word_start(sample_transcript: TranscriptEntity):
    """When target start is in the middle of a word (e.g. 13.4s during 'autonomous'), snap to word start (13.0s)."""
    aligner = ClipBoundaryAligner(transcript=sample_transcript)
    aligned_start, aligned_end = aligner.align_boundaries(
        target_start=13.4,
        target_end=31.5,
    )
    # 'autonomous' starts at 13.0, 'hook.' ends at 31.8
    assert aligned_start == pytest.approx(13.0, abs=0.1)
    assert aligned_end == pytest.approx(31.8, abs=0.2)
    assert aligned_start < aligned_end


def test_aligner_snaps_to_sentence_start_when_near(sample_transcript: TranscriptEntity):
    """When target start is close to a segment start (e.g. 11.2s), snap cleanly to segment start (11.0s)."""
    aligner = ClipBoundaryAligner(transcript=sample_transcript)
    aligned_start, aligned_end = aligner.align_boundaries(
        target_start=11.2,
        target_end=16.5,
    )
    assert aligned_start == pytest.approx(11.0, abs=0.1)
    assert aligned_end == pytest.approx(16.8, abs=0.2)


def test_aligner_clamps_within_audio_duration(sample_transcript: TranscriptEntity):
    """Aligned timestamps must never exceed [0.0, duration]."""
    aligner = ClipBoundaryAligner(transcript=sample_transcript)
    aligned_start, aligned_end = aligner.align_boundaries(
        target_start=-5.0,
        target_end=60.0,
    )
    assert aligned_start >= 0.0
    assert aligned_end <= sample_transcript.duration


def test_aligner_empty_transcript_fallback():
    """Handles empty transcript gracefully without crashing."""
    empty_transcript = TranscriptEntity(duration=30.0, segments=[])
    aligner = ClipBoundaryAligner(transcript=empty_transcript)
    aligned_start, aligned_end = aligner.align_boundaries(
        target_start=5.0,
        target_end=20.0,
    )
    assert aligned_start == 5.0
    assert aligned_end == 20.0


def test_aligner_picks_closest_segment_not_first_match():
    """Verify that _snap_end picks the CLOSEST segment end rather than the first matching segment within 2s."""
    s0 = TranscriptSegment(
        id=0,
        start=10.0,
        end=38.2,
        text="Setup of the story.",
        words=[WordTiming(word="Setup", start=10.0, end=10.5), WordTiming(word="story.", start=37.5, end=38.2)],
    )
    s1 = TranscriptSegment(
        id=1,
        start=38.5,
        end=40.0,
        text="The big punchline.",
        words=[WordTiming(word="The", start=38.5, end=38.8), WordTiming(word="punchline.", start=39.2, end=40.0)],
    )
    transcript = TranscriptEntity(language="en", duration=60.0, segments=[s0, s1])
    aligner = ClipBoundaryAligner(transcript=transcript)

    # Target 39.9s is only 0.1s away from s1.end (40.0), but 1.7s away from s0.end (38.2).
    # Previous buggy code returned 38.2 because it was the first segment <= 2.0s away.
    # New code must return s1.end + lead_out (~40.0s).
    _, aligned_end = aligner.align_boundaries(target_start=10.0, target_end=39.9)
    assert aligned_end >= 39.9


def test_aligner_silence_snapping_does_not_pull_previous_word():
    """When target_start falls into silence between sentences, snap to upcoming sentence, not previous word."""
    w1 = WordTiming(word="yesterday.", start=5.0, end=5.6)
    w2 = WordTiming(word="However,", start=7.0, end=7.5)
    seg = TranscriptSegment(
        id=0, start=0.0, end=20.0, text="yesterday. However,", words=[w1, w2]
    )
    transcript = TranscriptEntity(language="en", duration=20.0, segments=[seg])
    aligner = ClipBoundaryAligner(transcript=transcript)

    # 6.0 is in the 1.4s silence between yesterday. and However,
    # Buggy code returned 5.0 (start of yesterday). Fixed code must start at or near However (>= 6.8).
    aligned_start, _ = aligner.align_boundaries(target_start=6.0, target_end=15.0)
    assert aligned_start >= 6.8
