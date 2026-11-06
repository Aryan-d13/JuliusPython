"""Integration tests for Phase 4 Semantic Content Intelligence & Viral Clip Selection.

Verifies end-to-end transcript analysis, boundary alignment, deduplication, and
multilingual scoring across English and Hindi speech.
Includes optional live Google Gemini test executed whenever GEMINI_API_KEY is configured.
"""

import os
from unittest.mock import AsyncMock, patch

import pytest

from julius.application.use_cases.analyze_transcript import (
    AnalysisResult,
    AnalyzeTranscriptUseCase,
)
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)
from julius.infrastructure.llm.gemini_adapter import GeminiSemanticAdapter
from julius.infrastructure.llm.schemas import (
    LLMClipCandidate,
    LLMSemanticAnalysisResponse,
)


@pytest.fixture
def long_multilingual_transcript() -> TranscriptEntity:
    """Creates a comprehensive 120-second transcript containing English and Hindi segments."""
    segments = [
        TranscriptSegment(
            id=0,
            start=0.0,
            end=25.0,
            text="The single biggest mistake engineers make when scaling video processing is doing it synchronously.",
            words=[
                WordTiming(word="The", start=0.0, end=0.2),
                WordTiming(word="single", start=0.25, end=0.6),
                WordTiming(word="biggest", start=0.65, end=1.0),
                WordTiming(word="mistake", start=1.05, end=1.5),
                WordTiming(word="synchronously.", start=24.0, end=25.0),
            ],
        ),
        TranscriptSegment(
            id=1,
            start=25.5,
            end=60.0,
            text="Once you decouple media downloading, neural speech transcription, and GPU rendering via message queues, throughput jumps ten-fold.",
            words=[
                WordTiming(word="Once", start=25.5, end=26.0),
                WordTiming(word="ten-fold.", start=59.0, end=60.0),
            ],
        ),
        TranscriptSegment(
            id=2,
            start=65.0,
            end=95.0,
            text="नमस्ते दोस्तों, अगर आप वास्तविक समय में वीडियो प्रोसेस करना चाहते हैं, तो हार्डवेयर एक्सेलेरेशन अनिवार्य है.",
            words=[
                WordTiming(word="नमस्ते", start=65.0, end=65.8),
                WordTiming(word="दोस्तों,", start=65.9, end=66.5),
                WordTiming(word="है.", start=94.2, end=95.0),
            ],
        ),
        TranscriptSegment(
            id=3,
            start=96.0,
            end=120.0,
            text="NVIDIA NVENC और CUDA कोर का उपयोग करके हम रेंडरिंग समय को अस्सी प्रतिशत तक कम कर सकते हैं.",
            words=[
                WordTiming(word="NVIDIA", start=96.0, end=96.8),
                WordTiming(word="हैं.", start=119.0, end=120.0),
            ],
        ),
    ]
    return TranscriptEntity(
        language="mixed",
        duration=120.0,
        segments=segments,
    )


@pytest.mark.asyncio
async def test_end_to_end_semantic_analysis_pipeline(
    long_multilingual_transcript: TranscriptEntity,
):
    """Verifies complete analysis pipeline: chunking -> LLM response -> boundary alignment -> ranking."""
    adapter = GeminiSemanticAdapter(api_key="mock_key_for_integration")

    mock_llm_response = LLMSemanticAnalysisResponse(
        clips=[
            LLMClipCandidate(
                title="The Synchronous Video Scaling Trap",
                hook="The single biggest mistake engineers make when scaling video processing is doing it synchronously.",
                summary="Explains why decoupling video pipelines into asynchronous tasks yields 10x throughput.",
                start_time=0.0,
                end_time=60.0,
                category="insight",
                language="en",
                virality_score=95,
                completeness_score=10,
                rationale="Immediate controversy hook followed by technical architecture solution.",
                tags=["#software", "#scaling", "#architecture"],
            ),
            LLMClipCandidate(
                title="हार्डवेयर एक्सेलेरेशन और रेंडरिंग स्पीड",
                hook="नमस्ते दोस्तों, अगर आप वास्तविक समय में वीडियो प्रोसेस करना चाहते हैं, तो हार्डवेयर एक्सेलेरेशन अनिवार्य है.",
                summary="एनवीडिया एनवेनक और कुडा का उपयोग करके 80 प्रतिशत रेंडरिंग समय बचाएं.",
                start_time=65.0,
                end_time=120.0,
                category="education",
                language="hi",
                virality_score=92,
                completeness_score=9,
                rationale="Practical hardware acceleration advice in clear Hindi.",
                tags=["#hindi", "#nvidia", "#tech"],
            ),
        ],
        overall_summary="Video architecture and hardware acceleration guide.",
        content_theme="High Performance Computing",
    )

    with patch.object(
        adapter,
        "_call_gemini_with_retry",
        new_callable=AsyncMock,
        return_value=mock_llm_response,
    ):
        use_case = AnalyzeTranscriptUseCase(analyzer=adapter, provider="gemini")
        result = await use_case.execute(
            transcript_source=long_multilingual_transcript,
            job_id="job-integration-001",
            max_clips=3,
            min_duration_seconds=20.0,
            max_duration_seconds=70.0,
        )

        assert isinstance(result, AnalysisResult)
        assert result.total_candidates == 2
        assert len(result.candidates) == 2

        c1, c2 = result.candidates[0], result.candidates[1]

        # Candidate 1: English architectural clip
        assert c1.title == "The Synchronous Video Scaling Trap"
        assert c1.virality_score == 95
        assert c1.start_time == pytest.approx(0.0, abs=0.5)
        assert c1.end_time == pytest.approx(60.0, abs=0.5)
        assert c1.duration >= 20.0
        assert c1.selected_for_render is True

        # Candidate 2: Hindi hardware acceleration clip
        assert c2.language == "hi"
        assert c2.virality_score == 92
        # Devanagari script integrity verified
        assert any("\u0900" <= char <= "\u097f" for char in c2.title)
        assert c2.start_time == pytest.approx(65.0, abs=0.5)
        assert c2.end_time == pytest.approx(120.0, abs=0.5)

        # No temporal overlap between candidates
        assert c1.end_time <= c2.start_time


@pytest.mark.skipif(
    not os.environ.get("GEMINI_API_KEY"),
    reason="Live Gemini API test skipped: GEMINI_API_KEY environment variable not set",
)
@pytest.mark.asyncio
async def test_live_gemini_api_integration(
    long_multilingual_transcript: TranscriptEntity,
):
    """Executes real call to Google Gemini 2.0 Flash when GEMINI_API_KEY is supplied."""
    adapter = GeminiSemanticAdapter()
    clips = await adapter.extract_viral_clips(
        job_id="live-gemini-test",
        transcript=long_multilingual_transcript,
        max_clips=2,
        min_duration_seconds=20.0,
        max_duration_seconds=70.0,
    )

    assert isinstance(clips, list)
    assert len(clips) >= 1
    for clip in clips:
        assert isinstance(clip, ClipCandidate)
        assert 1 <= clip.virality_score <= 100
        assert 1 <= clip.completeness_score <= 10
        assert clip.start_time < clip.end_time
        assert clip.title != ""
