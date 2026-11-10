"""Clip Domain Model.

Encapsulates AI-identified short-form clip candidates, virality ratings, and boundaries.
"""

from pydantic import BaseModel, Field, model_validator


class ClipCandidate(BaseModel):
    """A high-retention segment extracted from long-form content by the AI agent."""

    id: str = Field(..., description="Unique clip candidate identifier")
    job_id: str = Field(..., description="Parent job identifier")
    start_time: float = Field(..., ge=0.0, description="Start timestamp in source video (seconds)")
    end_time: float = Field(..., ge=0.0, description="End timestamp in source video (seconds)")
    duration: float = Field(
        default=0.0, description="Duration in seconds (derived from end - start)"
    )
    title: str = Field(..., min_length=1, description="Engaging title for the clip")
    hook: str = Field(..., min_length=1, description="Opening attention hook sentence")
    pov_en: str = Field(default="", description="English viral POV hook headline (5-6 words, max 7 words)")
    pov_hi: str = Field(default="", description="Hindi viral POV hook headline in Devanagari script (5-6 words, max 7 words)")
    virality_score: int = Field(
        ..., ge=1, le=100, description="Predicted virality retention score (1 to 100)"
    )
    rationale: str = Field(
        ..., description="Editorial rationale explaining why this segment was selected"
    )
    summary: str = Field(default="", description="Concise synopsis of the clip content")
    category: str = Field(
        default="general",
        description="Content category (e.g. story, opinion, education, humor, revelation)",
    )
    language: str = Field(default="en", description="Primary spoken language of the clip")
    completeness_score: int = Field(
        default=8,
        ge=1,
        le=10,
        description="Standalone narrative completeness score (1 to 10)",
    )
    tags: list[str] = Field(
        default_factory=list, description="Recommended platform hashtags (e.g. #tech)"
    )
    selected_for_render: bool = Field(
        default=True, description="Whether this clip is designated for rendering"
    )

    @model_validator(mode="after")
    def validate_bounds_and_duration(self) -> "ClipCandidate":
        if self.start_time >= self.end_time:
            raise ValueError(
                f"Clip start_time ({self.start_time}s) must precede end_time ({self.end_time}s)"
            )

        calculated_duration = round(self.end_time - self.start_time, 3)
        if self.duration <= 0.0:
            self.duration = calculated_duration
        return self
