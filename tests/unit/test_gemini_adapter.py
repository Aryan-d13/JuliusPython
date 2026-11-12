"""Unit tests for GeminiSemanticAdapter."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.infrastructure.llm.exceptions import (
    EmptyTranscriptError,
    InvalidLlmResponseError,
    MissingApiKeyError,
)
from julius.infrastructure.llm.gemini_adapter import GeminiSemanticAdapter


@pytest.fixture
def mock_english_transcript() -> TranscriptEntity:
    segments = [
        TranscriptSegment(
            id=0,
            start=0.0,
            end=15.0,
            text="Building AI video platforms requires robust asynchronous architectures.",
            words=[
                WordTiming(word="Building", start=0.0, end=0.8),
                WordTiming(word="AI", start=0.85, end=1.2),
                WordTiming(word="video", start=1.25, end=1.8),
                WordTiming(word="platforms", start=1.85, end=2.5),
            ],
        ),
        TranscriptSegment(
            id=1,
            start=16.0,
            end=45.0,
            text="When you optimize inference latency, you unlock real-time video generation at scale.",
            words=[
                WordTiming(word="When", start=16.0, end=16.5),
                WordTiming(word="you", start=16.55, end=16.8),
                WordTiming(word="optimize", start=16.9, end=17.5),
                WordTiming(word="scale.", start=44.0, end=45.0),
            ],
        ),
    ]
    return TranscriptEntity(language="en", duration=60.0, segments=segments)


@pytest.fixture
def mock_hindi_transcript() -> TranscriptEntity:
    segments = [
        TranscriptSegment(
            id=0,
            start=0.0,
            end=18.0,
            text="नमस्ते दोस्तों, आज हम आर्टिफिशियल इंटेलिजेंस के भविष्य पर चर्चा करेंगे.",
            words=[
                WordTiming(word="नमस्ते", start=0.0, end=0.9),
                WordTiming(word="दोस्तों,", start=0.95, end=1.5),
            ],
        ),
        TranscriptSegment(
            id=1,
            start=18.5,
            end=48.0,
            text="यह तकनीक वीडियो निर्माण की पूरी प्रक्रिया को पूरी तरह से बदल रही है.",
            words=[
                WordTiming(word="यह", start=18.5, end=18.9),
                WordTiming(word="है.", start=47.2, end=48.0),
            ],
        ),
    ]
    return TranscriptEntity(language="hi", duration=60.0, segments=segments)


@pytest.mark.asyncio
async def test_gemini_missing_api_key_raises_error(mock_english_transcript: TranscriptEntity):
    adapter = GeminiSemanticAdapter(api_key=None)
    with patch("julius.infrastructure.llm.gemini_adapter.get_settings") as mock_settings:
        mock_settings.return_value.gemini_api_key = None
        adapter.api_key = None
        with pytest.raises(MissingApiKeyError, match="Google Gemini API key not configured"):
            await adapter.extract_viral_clips(
                job_id="job-1",
                transcript=mock_english_transcript,
            )


@pytest.mark.asyncio
async def test_gemini_empty_transcript_raises_error():
    adapter = GeminiSemanticAdapter(api_key="fake_key")
    empty_transcript = TranscriptEntity(duration=0.0, segments=[])
    with pytest.raises(EmptyTranscriptError):
        await adapter.extract_viral_clips(job_id="job-1", transcript=empty_transcript)


@pytest.mark.asyncio
async def test_gemini_short_transcript_returns_empty():
    adapter = GeminiSemanticAdapter(api_key="fake_key")
    short_transcript = TranscriptEntity(
        duration=15.0,
        segments=[TranscriptSegment(id=0, start=0.0, end=12.0, text="Too short.", words=[])],
    )
    res = await adapter.extract_viral_clips(
        job_id="job-1",
        transcript=short_transcript,
        min_duration_seconds=30.0,
    )
    assert res == []


@pytest.mark.asyncio
async def test_gemini_successful_extraction_english(mock_english_transcript: TranscriptEntity):
    adapter = GeminiSemanticAdapter(api_key="fake_key")

    mock_llm_json = {
        "clips": [
            {
                "title": "Unlocking Real-Time AI Video",
                "hook": "Building AI video platforms requires robust asynchronous architectures.",
                "summary": "Explains latency optimization in generative video.",
                "start_time": 0.0,
                "end_time": 45.0,
                "category": "education",
                "language": "en",
                "virality_score": 93,
                "completeness_score": 9,
                "rationale": "High curiosity gap and technical insight.",
                "tags": ["#ai", "#video", "#tech"],
            }
        ],
        "overall_summary": "Architecture for autonomous video pipelines.",
        "content_theme": "Software Architecture",
    }

    mock_response = MagicMock()
    mock_response.text = json.dumps(mock_llm_json)

    with patch.object(
        adapter,
        "_call_gemini_with_retry",
        new_callable=AsyncMock,
    ) as mock_call:
        from julius.infrastructure.llm.schemas import LLMSemanticAnalysisResponse

        mock_call.return_value = LLMSemanticAnalysisResponse.model_validate(mock_llm_json)

        clips = await adapter.extract_viral_clips(
            job_id="job-eng-101",
            transcript=mock_english_transcript,
            min_duration_seconds=25.0,
            max_duration_seconds=60.0,
        )

        assert len(clips) == 1
        clip = clips[0]
        assert clip.title == "Unlocking Real-Time AI Video"
        assert clip.virality_score == 93
        assert clip.category == "education"
        assert clip.start_time >= 0.0
        assert clip.end_time <= mock_english_transcript.duration


@pytest.mark.asyncio
async def test_gemini_successful_extraction_hindi(mock_hindi_transcript: TranscriptEntity):
    adapter = GeminiSemanticAdapter(api_key="fake_key")

    mock_llm_json = {
        "clips": [
            {
                "title": "आर्टिफिशियल इंटेलिजेंस का भविष्य",
                "hook": "नमस्ते दोस्तों, आज हम आर्टिफिशियल इंटेलिजेंस के भविष्य पर चर्चा करेंगे.",
                "summary": "वीडियो निर्माण में एआई का क्रांतिकारी प्रभाव.",
                "start_time": 0.0,
                "end_time": 48.0,
                "category": "revelation",
                "language": "hi",
                "virality_score": 96,
                "completeness_score": 9,
                "rationale": "High emotional resonance in Hindi speaking tech audiences.",
                "tags": ["#ai", "#hindi", "#future"],
            }
        ],
        "overall_summary": "हिंदी में एआई का विश्लेषण.",
        "content_theme": "Technology & AI",
    }

    with patch.object(
        adapter,
        "_call_gemini_with_retry",
        new_callable=AsyncMock,
    ) as mock_call:
        from julius.infrastructure.llm.schemas import LLMSemanticAnalysisResponse

        mock_call.return_value = LLMSemanticAnalysisResponse.model_validate(mock_llm_json)

        clips = await adapter.extract_viral_clips(
            job_id="job-hi-102",
            transcript=mock_hindi_transcript,
        )

        assert len(clips) == 1
        clip = clips[0]
        assert clip.language == "hi"
        # Verify Devanagari script is preserved
        has_devanagari = any("\u0900" <= char <= "\u097f" for char in clip.title)
        assert has_devanagari
        assert clip.virality_score == 96


@pytest.mark.asyncio
async def test_gemini_invalid_json_raises_error(mock_english_transcript: TranscriptEntity):
    adapter = GeminiSemanticAdapter(api_key="fake_key")

    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.text = "NOT_A_VALID_JSON_STRING"
    mock_client.aio.models.generate_content.return_value = mock_resp
    adapter._client = mock_client

    with pytest.raises(InvalidLlmResponseError):
        await adapter._call_gemini_with_retry(
            system_instruction="system",
            user_prompt="user",
        )


@pytest.mark.asyncio
async def test_gemini_model_fallback_from_3_5_to_3_1():
    """Verify that when gemini-3.5-flash-lite fails, it automatically falls back to gemini-3.1-flash-lite."""
    adapter = GeminiSemanticAdapter(
        api_key="fake_key",
        model_name="gemini-3.5-flash-lite",
        fallback_model="gemini-3.1-flash-lite",
    )

    mock_client = MagicMock()
    mock_generate = AsyncMock()

    # First call (gemini-3.5-flash-lite) raises 404/not found
    # Second call (gemini-3.1-flash-lite) succeeds
    success_json = json.dumps({
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "Fallback 3.1 Clip",
                "hook": "Testing fallback",
                "pov_en": "Testing fallback to 3.1",
                "pov_hi": "3.1 पर फॉलबैक का परीक्षण",
                "summary": "Clip generated via 3.1 fallback",
                "virality_score": 9.0,
                "completeness_score": 9.0,
                "category": "education",
                "language": "en",
                "rationale": "High retention moment",
                "tags": ["#ai"],
            }
        ]
    })
    mock_success_resp = MagicMock(text=success_json)

    mock_generate.side_effect = [
        Exception("404 Model gemini-3.5-flash-lite not found"),
        mock_success_resp,
    ]
    mock_client.aio.models.generate_content = mock_generate
    adapter._client = mock_client

    result = await adapter._call_gemini_with_retry(
        system_instruction="system",
        user_prompt="user",
    )

    assert mock_generate.await_count == 2
    # Verify first call used 3.5, second used 3.1
    first_call_model = mock_generate.call_args_list[0].kwargs["model"]
    second_call_model = mock_generate.call_args_list[1].kwargs["model"]
    assert first_call_model == "gemini-3.5-flash-lite"
    assert second_call_model == "gemini-3.1-flash-lite"
    assert adapter.model_used == "gemini-3.1-flash-lite"
    assert len(result.clips) == 1
    assert result.clips[0].title == "Fallback 3.1 Clip"

