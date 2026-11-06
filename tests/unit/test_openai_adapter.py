"""Unit tests for OpenAISemanticAdapter."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.infrastructure.llm.exceptions import (
    EmptyTranscriptError,
    InvalidLlmResponseError,
    MissingApiKeyError,
)
from julius.infrastructure.llm.openai_adapter import OpenAISemanticAdapter


@pytest.fixture
def mock_hinglish_transcript() -> TranscriptEntity:
    segments = [
        TranscriptSegment(
            id=0,
            start=0.0,
            end=16.0,
            text="Agla step bahut interesting hai, lets look at how distributed queues scale.",
            words=[
                WordTiming(word="Agla", start=0.0, end=0.5),
                WordTiming(word="step", start=0.55, end=1.0),
                WordTiming(word="scale.", start=15.0, end=16.0),
            ],
        ),
        TranscriptSegment(
            id=1,
            start=16.5,
            end=48.0,
            text="Agar aap Redis use karte ho, you get lightning fast distributed task leases.",
            words=[
                WordTiming(word="Agar", start=16.5, end=17.0),
                WordTiming(word="leases.", start=47.0, end=48.0),
            ],
        ),
    ]
    return TranscriptEntity(language="hinglish", duration=55.0, segments=segments)


@pytest.mark.asyncio
async def test_openai_missing_api_key_raises_error(mock_hinglish_transcript: TranscriptEntity):
    adapter = OpenAISemanticAdapter(api_key=None)
    with patch("julius.infrastructure.llm.openai_adapter.get_settings") as mock_settings:
        mock_settings.return_value.openai_api_key = None
        adapter.api_key = None
        with pytest.raises(MissingApiKeyError, match="OpenAI API key not configured"):
            await adapter.extract_viral_clips(
                job_id="job-1",
                transcript=mock_hinglish_transcript,
            )


@pytest.mark.asyncio
async def test_openai_empty_transcript_raises_error():
    adapter = OpenAISemanticAdapter(api_key="fake_key")
    empty_transcript = TranscriptEntity(duration=0.0, segments=[])
    with pytest.raises(EmptyTranscriptError):
        await adapter.extract_viral_clips(job_id="job-1", transcript=empty_transcript)


@pytest.mark.asyncio
async def test_openai_successful_extraction_hinglish(mock_hinglish_transcript: TranscriptEntity):
    adapter = OpenAISemanticAdapter(api_key="fake_key")

    mock_llm_json = {
        "clips": [
            {
                "title": "Scaling Distributed Queues with Redis",
                "hook": "Agar aap Redis use karte ho, you get lightning fast distributed task leases.",
                "summary": "Explains how Redis powers sub-millisecond task queuing in Julius.",
                "start_time": 16.5,
                "end_time": 48.0,
                "category": "education",
                "language": "hinglish",
                "virality_score": 91,
                "completeness_score": 9,
                "rationale": "High value educational hook combining Hindi and English technical jargon.",
                "tags": ["#redis", "#dev", "#systems"],
            }
        ],
        "overall_summary": "Distributed systems engineering in Hinglish.",
        "content_theme": "Cloud Architecture",
    }

    with patch.object(
        adapter,
        "_call_openai_with_retry",
        new_callable=AsyncMock,
    ) as mock_call:
        from julius.infrastructure.llm.schemas import LLMSemanticAnalysisResponse

        mock_call.return_value = LLMSemanticAnalysisResponse.model_validate(mock_llm_json)

        clips = await adapter.extract_viral_clips(
            job_id="job-hinglish-01",
            transcript=mock_hinglish_transcript,
        )

        assert len(clips) == 1
        clip = clips[0]
        assert clip.title == "Scaling Distributed Queues with Redis"
        assert clip.language == "hinglish"
        assert clip.virality_score == 91
        assert "Redis" in clip.hook


@pytest.mark.asyncio
async def test_openai_fallback_to_json_object_mode():
    adapter = OpenAISemanticAdapter(api_key="fake_key")

    mock_client = MagicMock()
    # Simulate beta.chat.completions.parse failing/raising
    mock_client.beta.chat.completions.parse = AsyncMock(
        side_effect=RuntimeError("parse unsupported")
    )

    # Fallback chat.completions.create succeeds with json string
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(
        {
            "clips": [
                {
                    "title": "Fallback Success",
                    "hook": "This is a fallback hook.",
                    "summary": "Summary text.",
                    "start_time": 0.0,
                    "end_time": 30.0,
                    "category": "story",
                    "language": "en",
                    "virality_score": 85,
                    "completeness_score": 8,
                    "rationale": "Fallback test rationale.",
                    "tags": ["#test"],
                }
            ],
            "overall_summary": "Fallback summary",
            "content_theme": "Testing",
        }
    )
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]
    mock_client.chat.completions.create = AsyncMock(return_value=mock_completion)

    adapter._client = mock_client

    result = await adapter._call_openai_with_retry("system prompt", "user prompt")
    assert len(result.clips) == 1
    assert result.clips[0].title == "Fallback Success"


@pytest.mark.asyncio
async def test_openai_invalid_json_raises_error():
    adapter = OpenAISemanticAdapter(api_key="fake_key")

    mock_client = MagicMock()
    mock_client.beta.chat.completions.parse = AsyncMock(side_effect=RuntimeError("parse error"))
    mock_choice = MagicMock()
    mock_choice.message.content = "INVALID_JSON_HERE"
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]
    mock_client.chat.completions.create = AsyncMock(return_value=mock_completion)
    adapter._client = mock_client

    with pytest.raises(InvalidLlmResponseError):
        await adapter._call_openai_with_retry("system", "user")
