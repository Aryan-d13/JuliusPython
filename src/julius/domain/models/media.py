"""Media Domain Model.

Encapsulates technical audio-visual metadata discovered via media probing.
"""

from pydantic import BaseModel, Field


class MediaProbeResult(BaseModel):
    """Normalized technical inspection properties of a video or audio file."""

    duration: float = Field(..., gt=0.0, description="Total media duration in seconds")
    width: int = Field(..., gt=0, description="Horizontal frame dimension in pixels")
    height: int = Field(..., gt=0, description="Vertical frame dimension in pixels")
    fps: float = Field(..., gt=0.0, description="Video framerate in frames per second")
    video_codec: str = Field(
        ..., description="Video compression codec (e.g. h264, vp9, av1)"
    )
    audio_codec: str | None = Field(
        default=None, description="Audio compression codec (e.g. aac, opus, mp3)"
    )
    audio_sample_rate: int | None = Field(
        default=None, gt=0, description="Audio sampling rate in Hz (e.g. 48000)"
    )
    audio_channels: int | None = Field(
        default=None,
        gt=0,
        description="Number of audio channels (e.g. 1=mono, 2=stereo)",
    )
    bitrate: int | None = Field(
        default=None, gt=0, description="Average media stream bitrate in bps"
    )

    @property
    def is_vertical(self) -> bool:
        """Indicates whether the video is oriented vertically (height > width)."""
        return self.height > self.width

    @property
    def aspect_ratio(self) -> float:
        """Returns the frame aspect ratio (width / height)."""
        return self.width / self.height
