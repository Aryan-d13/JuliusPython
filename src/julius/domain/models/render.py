"""Render Domain Model.

Encapsulates visual composition options, typography styles, and rendering specifications.
"""

from enum import Enum

from pydantic import BaseModel, Field


class LayoutMode(str, Enum):
    """Aspect ratio transformation layout strategies."""

    BLURRED_BACKGROUND = "blurred_background"
    CENTER_CROP = "center_crop"
    SPLIT_SCREEN = "split_screen"


class SubtitleStyle(BaseModel):
    """Visual styling attributes for animated subtitle overlays."""

    font_name: str = Field(default="Inter", description="Font typeface family name")
    font_size: int = Field(
        default=54, gt=0, description="Font size in typographical points"
    )
    primary_color: str = Field(
        default="&H00FFFFFF",
        description="Base dialogue text color in ASS BGR hex (default White)",
    )
    highlight_color: str = Field(
        default="&H0000E8FF",
        description="Active word karaoke color in ASS BGR hex (default Gold/Yellow)",
    )
    outline_color: str = Field(
        default="&H00000000",
        description="Text outline border color in ASS BGR hex (default Black)",
    )
    outline_width: int = Field(
        default=3, ge=0, description="Outline stroke thickness in pixels"
    )
    shadow_depth: int = Field(
        default=2, ge=0, description="Drop shadow depth in pixels"
    )
    max_words_per_line: int = Field(
        default=4, ge=1, le=10, description="Maximum word clustering per subtitle line"
    )
    uppercase: bool = Field(
        default=True,
        description="Whether to transform caption text to uppercase for legibility",
    )
    bottom_margin: int = Field(
        default=450,
        ge=0,
        description="Distance from bottom frame margin to clear social UI",
    )


class RenderPlan(BaseModel):
    """Execution blueprint for rendering a specific clip into high-impact vertical video."""

    clip_id: str = Field(..., description="Target clip identifier")
    source_video_path: str = Field(
        ..., description="Absolute local path to raw source media file"
    )
    output_video_path: str = Field(
        ..., description="Target path where rendered MP4 should be persisted"
    )
    start_time: float = Field(
        ..., ge=0.0, description="Start offset timestamp in source video"
    )
    end_time: float = Field(
        ..., ge=0.0, description="End offset timestamp in source video"
    )
    layout: LayoutMode = Field(
        default=LayoutMode.BLURRED_BACKGROUND, description="Visual composition preset"
    )
    subtitle_style: SubtitleStyle = Field(
        default_factory=SubtitleStyle, description="Subtitle styling configuration"
    )
    target_width: int = Field(
        default=1080, gt=0, description="Canvas horizontal resolution"
    )
    target_height: int = Field(
        default=1920, gt=0, description="Canvas vertical resolution"
    )
    use_hardware_accel: bool = Field(
        default=True, description="Enable GPU acceleration (NVENC) if supported"
    )
