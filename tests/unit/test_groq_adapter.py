"""Unit tests for Groq Semantic Content Intelligence Adapter and fallback behavior."""

import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from julius.application.use_cases.analyze_transcript import AnalyzeTranscriptUseCase
from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)
from julius.infrastructure.llm.exceptions import MissingApiKeyError
from julius.infrastructure.llm.groq_adapter import (
    FALLBACK_GROQ_MODEL,
    PRIMARY_GROQ_MODEL,
    GroqSemanticAdapter,
)


@pytest.fixture
def sample_transcript() -> TranscriptEntity:
    return TranscriptEntity(
        full_text="Hello and welcome to this video about coding in Python. We will explore fast data structures today.",
        language="en",
        duration=45.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=0.0,
                end=15.0,
                text="Hello and welcome to this video about coding in Python.",
                words=[
                    WordTiming(word="Hello", start=0.0, end=0.8, probability=0.99),
                    WordTiming(word="and", start=0.9, end=1.2, probability=0.99),
                    WordTiming(word="welcome", start=1.3, end=2.0, probability=0.99),
                    WordTiming(word="to", start=2.1, end=2.3, probability=0.99),
                    WordTiming(word="this", start=2.4, end=2.7, probability=0.99),
                    WordTiming(word="video", start=2.8, end=3.5, probability=0.99),
                ],
            ),
            TranscriptSegment(
                id=1,
                start=15.0,
                end=45.0,
                text="We will explore fast data structures today.",
                words=[
                    WordTiming(word="We", start=15.0, end=15.5, probability=0.99),
                    WordTiming(word="will", start=15.6, end=16.0, probability=0.99),
                    WordTiming(word="explore", start=16.1, end=17.0, probability=0.99),
                    WordTiming(word="fast", start=17.1, end=17.8, probability=0.99),
                    WordTiming(word="structures", start=17.9, end=19.0, probability=0.99),
                    WordTiming(word="today.", start=19.1, end=20.0, probability=0.99),
                ],
            ),
        ],
    )


def test_groq_adapter_missing_api_key_raises_error():
    with patch("julius.infrastructure.llm.groq_adapter.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(groq_api_key=None, groq_model=PRIMARY_GROQ_MODEL)
        adapter = GroqSemanticAdapter(api_key=None)
        with pytest.raises(MissingApiKeyError):
            _ = adapter.client


def test_groq_adapter_initialization_defaults():
    adapter = GroqSemanticAdapter(api_key="gsk_test123")
    assert adapter.api_key == "gsk_test123"
    assert adapter.model_name == PRIMARY_GROQ_MODEL


@pytest.mark.asyncio
async def test_groq_adapter_extract_viral_clips(sample_transcript):
    mock_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "Python Data Structures",
                "hook": "We will explore fast data structures today.",
                "pov_en": "Fast data structures in Python",
                "pov_hi": "पायथन में तेज़ डेटा संरचनाएं",
                "summary": "Exploring fast structures in python",
                "virality_score": 9.2,
                "completeness_score": 9.5,
                "category": "education",
                "language": "en",
                "rationale": "High curiosity hook on algorithms",
                "tags": ["#python", "#coding"],
            }
        ]
    }

    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(mock_payload)
    mock_response = MagicMock(choices=[mock_choice])

    adapter = GroqSemanticAdapter(api_key="gsk_test123")
    mock_client = AsyncMock()
    mock_client.chat.completions.create.return_value = mock_response
    adapter._client = mock_client

    clips = await adapter.extract_viral_clips(
        job_id="job-test-groq",
        transcript=sample_transcript,
        max_clips=3,
        min_duration_seconds=10.0,
        max_duration_seconds=30.0,
    )

    assert len(clips) == 1
    assert clips[0].title == "Python Data Structures"
    assert clips[0].virality_score == 9
    assert clips[0].pov_en == "Fast data structures in Python"
    mock_client.chat.completions.create.assert_awaited_once()


@pytest.mark.asyncio
async def test_groq_adapter_handles_markdown_json_wrapping(sample_transcript):
    raw_json = json.dumps({
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "Wrapped JSON",
                "hook": "Hook statement",
                "pov_en": "Short POV",
                "pov_hi": "छोटा POV",
                "summary": "Summary text",
                "virality_score": 8.0,
                "completeness_score": 8.0,
                "category": "tech",
                "language": "en",
                "rationale": "Strong hook",
                "tags": ["#tech"],
            }
        ]
    })
    # Wrap in markdown code fences
    wrapped = f"```json\n{raw_json}\n```"

    mock_choice = MagicMock()
    mock_choice.message.content = wrapped
    mock_response = MagicMock(choices=[mock_choice])

    adapter = GroqSemanticAdapter(api_key="gsk_test123")
    mock_client = AsyncMock()
    mock_client.chat.completions.create.return_value = mock_response
    adapter._client = mock_client

    clips = await adapter.extract_viral_clips(
        job_id="job-markdown-test",
        transcript=sample_transcript,
        max_clips=1,
        min_duration_seconds=10.0,
        max_duration_seconds=30.0,
    )
    assert len(clips) == 1
    assert clips[0].title == "Wrapped JSON"


@pytest.mark.asyncio
async def test_groq_model_fallback_from_qwen_to_gpt_oss_120b(sample_transcript):
    """Verify that when Groq qwen model fails, it falls back to openai/gpt-oss-120b."""
    mock_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "GPT-OSS-120B Clip",
                "hook": "Fallback to 120b model",
                "pov_en": "Insight from 120B",
                "pov_hi": "120B से अंतर्दृष्टि",
                "summary": "Generated by 120B fallback",
                "virality_score": 9.0,
                "completeness_score": 9.0,
                "category": "tech",
                "language": "en",
                "rationale": "High quality fallback",
                "tags": ["#groq", "#120b"],
            }
        ]
    }
    mock_choice = MagicMock(message=MagicMock(content=json.dumps(mock_payload)))
    mock_success_resp = MagicMock(choices=[mock_choice])

    adapter = GroqSemanticAdapter(
        api_key="gsk_test123",
        model_name="qwen/qwen3.8-27b",
    )
    assert FALLBACK_GROQ_MODEL == "openai/gpt-oss-120b"

    mock_client = AsyncMock()
    # First call (qwen) fails, second call (openai/gpt-oss-120b) succeeds
    mock_client.chat.completions.create.side_effect = [
        RuntimeError("429 Rate limit on qwen/qwen3.8-27b"),
        mock_success_resp,
    ]
    adapter._client = mock_client

    clips = await adapter.extract_viral_clips(
        job_id="job-120b-test",
        transcript=sample_transcript,
        max_clips=1,
        min_duration_seconds=10.0,
        max_duration_seconds=30.0,
    )

    assert mock_client.chat.completions.create.await_count == 2
    first_model = mock_client.chat.completions.create.call_args_list[0].kwargs["model"]
    second_model = mock_client.chat.completions.create.call_args_list[1].kwargs["model"]
    assert first_model == "qwen/qwen3.8-27b"
    assert second_model == "openai/gpt-oss-120b"
    assert len(clips) == 1
    assert clips[0].title == "GPT-OSS-120B Clip"



@pytest.mark.asyncio
async def test_analyze_transcript_falls_back_to_groq(sample_transcript):
    mock_gemini = AsyncMock()
    mock_gemini.extract_viral_clips.side_effect = RuntimeError("503 UNAVAILABLE Model overloaded")

    mock_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "Groq Fallback Clip",
                "hook": "We will explore fast structures.",
                "pov_en": "Fast structures explored here",
                "pov_hi": "तेज़ संरचनाएं यहां खोजी गईं",
                "summary": "Analysis via Groq",
                "virality_score": 9.0,
                "completeness_score": 9.0,
                "category": "education",
                "language": "en",
                "rationale": "High value insight",
                "tags": ["#education"],
            }
        ]
    }

    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(mock_payload)
    mock_groq_resp = MagicMock(choices=[mock_choice])

    with patch("julius.application.use_cases.analyze_transcript.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            llm_provider="gemini",
            groq_api_key="gsk_fallback_key",
            groq_model="llama-3.3-70b-versatile",
            openai_api_key=None,
        )

        with patch("julius.infrastructure.llm.groq_adapter.AsyncGroq") as mock_groq_cls:
            mock_client_instance = AsyncMock()
            mock_client_instance.chat.completions.create.return_value = mock_groq_resp
            mock_groq_cls.return_value = mock_client_instance

            use_case = AnalyzeTranscriptUseCase(analyzer=mock_gemini, provider="gemini")
            result = await use_case.execute(
                transcript_source=sample_transcript,
                job_id="job-fallback-1",
                min_duration_seconds=10.0,
                max_duration_seconds=30.0,
            )

            assert result.provider_used == "groq-fallback"
            assert result.total_candidates == 1
            assert result.candidates[0].title == "Groq Fallback Clip"


@pytest.mark.asyncio
async def test_groq_adapter_falls_back_to_openrouter_on_rate_limit(sample_transcript):
    adapter = GroqSemanticAdapter(
        api_key="gsk_failing_key",
        openrouter_api_key="sk-or-test-key",
        openrouter_model="baidu/ernie-5.5-flash-preview:free",
    )

    # Groq client will throw rate limit 429
    mock_client = AsyncMock()
    mock_client.chat.completions.create.side_effect = RuntimeError("429 Too Many Requests: Rate limit reached")
    adapter._client = mock_client

    # OpenRouter mock response
    mock_or_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "OpenRouter Saved The Day",
                "hook": "We will explore fast structures.",
                "pov_en": "Fast structures explored here",
                "pov_hi": "तेज़ संरचनाएं",
                "summary": "Rescued via OpenRouter fallback",
                "virality_score": 9.5,
                "completeness_score": 9.0,
                "category": "education",
                "language": "en",
                "rationale": "High value insight",
                "tags": ["#fast", "#python"],
            }
        ]
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps(mock_or_payload)}}]
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        clips = await adapter.extract_viral_clips(
            job_id="job-or-test",
            transcript=sample_transcript,
            max_clips=1,
            min_duration_seconds=10.0,
            max_duration_seconds=30.0,
        )

        assert len(clips) == 1
        assert clips[0].title == "OpenRouter Saved The Day"
        assert mock_post.called
        # Verify endpoint called was OpenRouter
        called_url = mock_post.call_args[0][0]
        assert "openrouter.ai" in called_url


@pytest.mark.asyncio
async def test_analyze_transcript_falls_back_to_openrouter(sample_transcript):
    mock_gemini = AsyncMock()
    mock_gemini.extract_viral_clips.side_effect = RuntimeError("Gemini 503")

    mock_or_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 20.0,
                "title": "Tertiary OpenRouter Clip",
                "hook": "Hook text",
                "pov_en": "POV English",
                "pov_hi": "POV Hindi",
                "summary": "Summary text",
                "virality_score": 9.0,
                "completeness_score": 9.0,
                "category": "education",
                "language": "en",
                "rationale": "Great rationale",
                "tags": ["#trending"],
            }
        ]
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps(mock_or_payload)}}]
    }

    with patch("julius.application.use_cases.analyze_transcript.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            llm_provider="gemini",
            groq_api_key=None,  # No Groq
            openrouter_api_key="sk-or-test-key",
            openrouter_model="baidu/ernie-5.5-flash-preview:free",
            openai_api_key=None,
        )

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_resp

            use_case = AnalyzeTranscriptUseCase(analyzer=mock_gemini, provider="gemini")
            result = await use_case.execute(
                transcript_source=sample_transcript,
                job_id="job-or-uc-test",
                min_duration_seconds=10.0,
                max_duration_seconds=30.0,
            )

            assert result.provider_used == "openrouter-fallback"
            assert result.total_candidates == 1
            assert result.candidates[0].title == "Tertiary OpenRouter Clip"


@pytest.mark.asyncio
async def test_groq_adapter_single_pass_on_long_transcript():
    """Verify that a 30-minute transcript is processed in 1 single pass, not chunked."""
    # Build a 30-minute transcript (1800 seconds, 10 segments of 180s each)
    segments = []
    for i in range(10):
        start = float(i * 180)
        end = float((i + 1) * 180)
        # Add words spaced through the segment
        words = [
            WordTiming(word=f"Segment{i}", start=start, end=start + 1.0, probability=0.99),
            WordTiming(word="middle", start=start + 40.0, end=start + 41.0, probability=0.99),
            WordTiming(word="target", start=start + 50.0, end=start + 51.0, probability=0.99),
            WordTiming(word="insight", start=end - 2.0, end=end - 0.5, probability=0.99),
        ]
        segments.append(
            TranscriptSegment(
                id=i,
                start=start,
                end=end,
                text=f"Segment {i} discussing deep topics and interesting insights at timestamp {start}.",
                words=words,
            )
        )
    long_transcript = TranscriptEntity(
        full_text="Long 30-minute recording content.",
        language="en",
        duration=1800.0,
        segments=segments,
    )

    mock_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 60.0,
                "title": "Global Top Moment",
                "hook": "Segment 0 discussing deep topics",
                "pov_en": "Insight from 30min video",
                "pov_hi": "30 मिनट के वीडियो से अंतर्दृष्टि",
                "summary": "Full global context highlight",
                "virality_score": 10.0,
                "completeness_score": 9.5,
                "category": "education",
                "language": "en",
                "rationale": "Selected across full 30-minute context",
                "tags": ["#shorts"],
            }
        ]
    }
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(mock_payload)
    mock_response = MagicMock(choices=[mock_choice])

    adapter = GroqSemanticAdapter(api_key="gsk_test123")
    mock_client = AsyncMock()
    mock_client.chat.completions.create.return_value = mock_response
    adapter._client = mock_client

    clips = await adapter.extract_viral_clips(
        job_id="job-long-single-pass",
        transcript=long_transcript,
        max_clips=5,
        min_duration_seconds=30.0,
        max_duration_seconds=60.0,
    )

    # Must be called EXACTLY ONCE (single pass), not 3-4 chunked calls!
    assert mock_client.chat.completions.create.await_count == 1
    assert len(clips) == 1
    assert clips[0].title == "Global Top Moment"

