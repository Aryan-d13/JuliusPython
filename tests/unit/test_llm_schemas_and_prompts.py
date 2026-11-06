"""Unit tests for structured LLM schemas and prompt formatting."""

import pytest
from pydantic import ValidationError

from julius.infrastructure.llm.prompts import (
    VIRAL_ANALYSIS_SYSTEM_PROMPT,
    format_transcript_for_analysis,
)
from julius.infrastructure.llm.schemas import (
    LLMClipCandidate,
    LLMSemanticAnalysisResponse,
)


def test_llm_clip_candidate_schema_valid():
    candidate = LLMClipCandidate(
        title="Why Transformers Beat RNNs",
        hook="In 2017, everything we knew about neural networks changed forever.",
        summary="Explains attention mechanism and quadratic scaling.",
        start_time=12.5,
        end_time=52.8,
        category="education",
        language="en",
        virality_score=92,
        completeness_score=9,
        rationale="Strong hook with educational payoff.",
        tags=["#ai", "#deeplearning"],
    )
    assert candidate.title == "Why Transformers Beat RNNs"
    assert candidate.virality_score == 92
    assert candidate.completeness_score == 9


def test_llm_clip_candidate_invalid_virality_score():
    with pytest.raises(ValidationError):
        LLMClipCandidate(
            title="Out of bounds",
            hook="Hook sentence",
            summary="Summary text",
            start_time=10.0,
            end_time=40.0,
            category="story",
            virality_score=150,  # Max is 100
            rationale="Rationale",
        )


def test_llm_semantic_analysis_response_schema():
    raw_json = """
    {
      "clips": [
        {
          "title": "The Golden Rule of Startups",
          "hook": "Most founders build features nobody asked for.",
          "summary": "Breakdown of customer discovery before writing code.",
          "start_time": 5.0,
          "end_time": 35.0,
          "category": "insight",
          "language": "en",
          "virality_score": 88,
          "completeness_score": 8,
          "rationale": "High relevance for founders.",
          "tags": ["#startups", "#entrepreneurship"]
        }
      ],
      "overall_summary": "Discussion on product market fit.",
      "content_theme": "Business & Startups"
    }
    """
    response = LLMSemanticAnalysisResponse.model_validate_json(raw_json)
    assert len(response.clips) == 1
    assert response.clips[0].title == "The Golden Rule of Startups"
    assert response.overall_summary == "Discussion on product market fit."


def test_prompt_formatting():
    formatted = format_transcript_for_analysis(
        segments_text_with_timestamps="[0.0s - 10.0s] Hello world.",
        min_duration=30.0,
        max_duration=60.0,
        max_clips=3,
        language_hint="hi",
    )
    assert "TARGET CLIP DURATION: 30 to 60 seconds." in formatted
    assert "PRIMARY DETECTED LANGUAGE: hi" in formatted
    assert "[0.0s - 10.0s] Hello world." in formatted
    assert "{min_duration}" not in VIRAL_ANALYSIS_SYSTEM_PROMPT.format(
        min_duration=30.0, max_duration=60.0, max_clips=5
    )
