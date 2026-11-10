"""Structured Pydantic Schemas for LLM Semantic Analysis Responses.

Defines the exact schema enforced on Google Gemini and OpenAI structured outputs.
"""

from typing import Any
from pydantic import BaseModel, Field, model_validator


class LLMClipCandidate(BaseModel):
    """Raw short-form clip candidate emitted by the semantic LLM."""

    title: str = Field(
        default="",
        description="Punchy, curiosity-inducing short-form video title",
    )
    hook: str = Field(
        default="",
        description="The opening spoken sentence or hook capturing viewer attention",
    )
    pov_en: str = Field(
        default="",
        description="Viral POV headline in English (5-6 words, hard max 7 words, no hashtags)",
    )
    pov_hi: str = Field(
        default="",
        description="Viral POV headline in natural conversational Hindi using Devanagari script (5-6 words, hard max 7 words, no hashtags)",
    )
    summary: str = Field(
        default="",
        description="Brief overview explaining what happens in this clip and the core takeaway",
    )
    start_time: float = Field(
        default=0.0,
        ge=0.0,
        description="Approximate start timestamp in seconds from the provided transcript",
    )
    end_time: float = Field(
        default=0.0,
        ge=0.0,
        description="Approximate end timestamp in seconds from the provided transcript",
    )
    category: str = Field(
        default="highlight",
        description="Primary content genre: story, opinion, revelation, education, humor, emotion, controversy, insight",
    )
    language: str = Field(
        default="en",
        description="Primary spoken language code (e.g. en, hi, hinglish)",
    )
    virality_score: int = Field(
        default=85,
        ge=1,
        le=100,
        description="Editorial retention score from 1 to 100 based on hook strength, curiosity gap, and takeaway",
    )
    completeness_score: int = Field(
        default=8,
        ge=1,
        le=10,
        description="Standalone completeness score from 1 to 10",
    )
    rationale: str = Field(
        default="",
        description="Editorial justification detailing why viewers will watch this clip to completion",
    )
    tags: list[str] = Field(
        default_factory=lambda: ["#shorts", "#viral"],
        description="3 to 5 targeted topic hashtags",
    )

    @model_validator(mode="before")
    @classmethod
    def _normalize_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Normalize timestamps
            if "start_time" not in data and "start" in data:
                data["start_time"] = float(data["start"])
            if "end_time" not in data and "end" in data:
                data["end_time"] = float(data["end"])
            # Normalize virality score
            if "virality_score" in data and data["virality_score"] is not None:
                try:
                    data["virality_score"] = int(round(float(data["virality_score"])))
                except (ValueError, TypeError):
                    data["virality_score"] = 85
            elif "score" in data and data["score"] is not None:
                try:
                    data["virality_score"] = int(round(float(data["score"])))
                except (ValueError, TypeError):
                    data["virality_score"] = 85

            # Normalize completeness score
            if "completeness_score" in data and data["completeness_score"] is not None:
                try:
                    data["completeness_score"] = int(round(float(data["completeness_score"])))
                except (ValueError, TypeError):
                    data["completeness_score"] = 8
            # Normalize text / hook / title / reasoning
            text_val = str(data.get("text") or "").strip()
            reason_val = str(data.get("reasoning") or "").strip()
            pov_en_val = str(data.get("pov_en") or "").strip()

            if not data.get("title"):
                data["title"] = pov_en_val or text_val[:50] or "Viral Moment"
            if not data.get("hook"):
                data["hook"] = pov_en_val or text_val[:80] or "Key Hook"
            if not data.get("summary"):
                data["summary"] = reason_val or text_val[:150] or pov_en_val
            if not data.get("rationale"):
                data["rationale"] = reason_val or "High viral retention"
        return data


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

    @model_validator(mode="before")
    @classmethod
    def _normalize_container(cls, data: Any) -> Any:
        if isinstance(data, list):
            return {"clips": data}
        if isinstance(data, dict):
            if "clips" not in data:
                for key in ("candidates", "results", "segments", "data"):
                    if key in data and isinstance(data[key], list):
                        data["clips"] = data[key]
                        break
        return data
