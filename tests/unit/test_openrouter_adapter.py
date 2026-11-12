"""Unit tests for OpenRouter Semantic Content Intelligence Adapter."""

import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)
from julius.infrastructure.llm.exceptions import MissingApiKeyError, RateLimitError
from julius.infrastructure.llm.openrouter_adapter import (
    DEFAULT_OPENROUTER_MODEL,
    OpenRouterSemanticAdapter,
)


@pytest.fixture
def sample_transcript() -> TranscriptEntity:
    return TranscriptEntity(
        full_text="Welcome to AI video clipping. Today we learn how autonomous agents find viral moments.",
        language="en",
        duration=40.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=0.0,
                end=20.0,
                text="Welcome to AI video clipping.",
                words=[
                    WordTiming(word="Welcome", start=0.0, end=0.8, probability=0.99),
                    WordTiming(word="to", start=0.9, end=1.2, probability=0.99),
                    WordTiming(word="AI", start=1.3, end=1.8, probability=0.99),
                    WordTiming(word="video", start=1.9, end=2.5, probability=0.99),
                    WordTiming(word="clipping.", start=2.6, end=3.5, probability=0.99),
                ],
            ),
            TranscriptSegment(
                id=1,
                start=20.0,
                end=40.0,
                text="Today we learn how autonomous agents find viral moments.",
                words=[
                    WordTiming(word="Today", start=20.0, end=20.5, probability=0.99),
                    WordTiming(word="we", start=20.6, end=21.0, probability=0.99),
                    WordTiming(word="learn", start=21.1, end=21.8, probability=0.99),
                    WordTiming(word="how", start=21.9, end=22.3, probability=0.99),
                    WordTiming(word="agents", start=22.4, end=23.0, probability=0.99),
                    WordTiming(word="find", start=23.1, end=23.5, probability=0.99),
                    WordTiming(word="viral", start=23.6, end=24.0, probability=0.99),
                    WordTiming(word="moments.", start=24.1, end=25.0, probability=0.99),
                ],
            ),
        ],
    )


def test_openrouter_missing_api_key_raises():
    with patch("julius.infrastructure.llm.openrouter_adapter.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(openrouter_api_key=None)
        adapter = OpenRouterSemanticAdapter(api_key=None)
        with pytest.raises(MissingApiKeyError):
            import asyncio
            asyncio.run(adapter._call_openrouter_with_retry("sys", "user"))


@pytest.mark.asyncio
async def test_openrouter_adapter_extract_viral_clips(sample_transcript):
    adapter = OpenRouterSemanticAdapter(api_key="sk-or-test-key")

    mock_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 25.0,
                "title": "Autonomous Agents in Action",
                "hook": "Learn how agents find viral moments.",
                "pov_en": "POV: AI is finding viral moments for you",
                "pov_hi": "POV: AI आपके लिए वायरल क्षण ढूंढ रहा है",
                "summary": "Exploration of autonomous agents.",
                "virality_score": 9.2,
                "completeness_score": 9.0,
                "category": "technology",
                "language": "en",
                "rationale": "High audience retention",
                "tags": ["#ai", "#viral"],
            }
        ]
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps(mock_payload)}}]
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        clips = await adapter.extract_viral_clips(
            job_id="job-or-direct-test",
            transcript=sample_transcript,
            max_clips=1,
            min_duration_seconds=10.0,
            max_duration_seconds=30.0,
        )

        assert len(clips) == 1
        assert clips[0].title == "Autonomous Agents in Action"
        assert clips[0].pov_en == "POV: AI is finding viral moments for you"
        assert clips[0].virality_score == 9
        assert mock_post.called


@pytest.mark.asyncio
async def test_openrouter_adapter_single_pass_on_long_transcript():
    """Verify that OpenRouter evaluates a 30-minute transcript in a single pass."""
    segments = []
    for i in range(10):
        start = float(i * 180)
        end = float((i + 1) * 180)
        words = [
            WordTiming(word=f"Topic{i}", start=start, end=start + 1.0, probability=0.99),
            WordTiming(word="middle", start=start + 35.0, end=start + 36.0, probability=0.99),
            WordTiming(word="target", start=start + 45.0, end=start + 46.0, probability=0.99),
            WordTiming(word="end", start=end - 2.0, end=end - 0.5, probability=0.99),
        ]
        segments.append(
            TranscriptSegment(
                id=i,
                start=start,
                end=end,
                text=f"Long speech topic segment {i} across the video.",
                words=words,
            )
        )
    long_transcript = TranscriptEntity(
        full_text="Long speech across 30 minutes.",
        language="en",
        duration=1800.0,
        segments=segments,
    )

    adapter = OpenRouterSemanticAdapter(api_key="sk-or-test-key")

    mock_payload = {
        "clips": [
            {
                "start_time": 0.0,
                "end_time": 45.0,
                "title": "Global OpenRouter Moment",
                "hook": "Long speech topic segment 0",
                "pov_en": "Insight from 30 minute video",
                "pov_hi": "30 मिनट के वीडियो से अंतर्दृष्टि",
                "summary": "Full global context highlight",
                "virality_score": 9.5,
                "completeness_score": 9.0,
                "category": "education",
                "language": "en",
                "rationale": "High quality segment from single pass",
                "tags": ["#shorts"],
            }
        ]
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps(mock_payload)}}]
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        clips = await adapter.extract_viral_clips(
            job_id="job-or-single-pass",
            transcript=long_transcript,
            max_clips=5,
            min_duration_seconds=30.0,
            max_duration_seconds=60.0,
        )

        # Single pass: HTTP POST should be called exactly once
        assert mock_post.call_count == 1
        assert len(clips) == 1
        assert clips[0].title == "Global OpenRouter Moment"

