"""Structured Pydantic Schemas for LLM Semantic Analysis Responses.

Defines the exact schema enforced on Google Gemini and OpenAI structured outputs.
"""

from pydantic import BaseModel, Field


class LLMClipCandidate(BaseModel):
    """Raw short-form clip candidate emitted by the semantic LLM."""

    title: str = Field(
        ...,
        min_length=3,
        max_length=100,
        description="Punchy, curiosity-inducing short-form video title (under 60 characters preferred)",
    )
    hook: str = Field(
        ...,
        min_length=5,
        description="The opening 1-2 spoken sentences capturing immediate viewer attention in the first 3 seconds",
    )
    summary: str = Field(
        ...,
        description="2-3 sentence overview explaining what happens in this clip and the core takeaway",
    )
    start_time: float = Field(
        ...,
        ge=0.0,
        description="Approximate start timestamp in seconds from the provided transcript",
    )
    end_time: float = Field(
        ...,
        gt=0.0,
        description="Approximate end timestamp in seconds from the provided transcript",
    )
    category: str = Field(
        ...,
        description="Primary content genre: story, opinion, revelation, education, humor, emotion, controversy, insight",
    )
    language: str = Field(
        default="en",
        description="Primary spoken language code (e.g. en, hi, hinglish)",
    )
    virality_score: int = Field(
        ...,
        ge=1,
        le=100,
        description="Editorial retention score from 1 to 100 based on hook strength, curiosity gap, and takeaway",
    )
    completeness_score: int = Field(
        default=8,
        ge=1,
        le=10,
        description="Standalone completeness score from 1 (fragmented) to 10 (fully self-contained story/thought)",
    )
    rationale: str = Field(
        ...,
        description="Editorial justification detailing why viewers will watch this clip to completion",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="3 to 5 targeted topic hashtags beginning with '#' (e.g. ['#ai', '#tech', '#story'])",
    )


class LLMSemanticAnalysisResponse(BaseModel):
    """Top-level container for structured LLM video intelligence output."""

    clips: list[LLMClipCandidate] = Field(
        default_factory=list,
        description="Extracted high-retention short-form video candidates (ranked by editorial virality)",
    )
    overall_summary: str = Field(
        default="",
        description="Executive summary of the entire transcript conversation or presentation",
    )
    content_theme: str = Field(
        default="",
        description="Identified macro theme or topic of the recording",
    )
