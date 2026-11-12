"""Transcript Domain Model.

Encapsulates transcribed speech, sentence segments, and word-level alignment data.
"""

from pydantic import BaseModel, Field, model_validator


class WordTiming(BaseModel):
    """Timestamped word token extracted from speech recognition."""

    word: str = Field(..., description="Spoken word token")
    start: float = Field(..., ge=0.0, description="Start timestamp in seconds")
    end: float = Field(..., ge=0.0, description="End timestamp in seconds")
    probability: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Recognition confidence probability"
    )

    @model_validator(mode="after")
    def validate_timestamp_order(self) -> "WordTiming":
        if self.start > self.end:
            raise ValueError(
                f"Word start timestamp ({self.start}) must not exceed end timestamp ({self.end})"
            )
        return self

    @property
    def duration(self) -> float:
        """Returns duration of word utterance in seconds."""
        return self.end - self.start

    @property
    def text(self) -> str:
        """Alias for word token string."""
        return self.word


class TranscriptSegment(BaseModel):
    """Contiguous sentence or phrasal segment in a transcript."""

    id: int = Field(..., description="Sequential segment index")
    start: float = Field(..., ge=0.0, description="Start timestamp of segment in seconds")
    end: float = Field(..., ge=0.0, description="End timestamp of segment in seconds")
    text: str = Field(..., description="Full text transcript of segment")
    words: list[WordTiming] = Field(
        default_factory=list, description="Word-level tokens comprising segment"
    )


class TranscriptEntity(BaseModel):
    """Aggregate entity representing an entire media transcription."""

    language: str = Field(
        default="en", description="Identified spoken language ISO code (e.g. en, hi)"
    )
    language_probability: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Confidence probability of detected language"
    )
    duration: float = Field(..., ge=0.0, description="Total speech duration in seconds")
    segments: list[TranscriptSegment] = Field(
        default_factory=list, description="Array of transcript segments"
    )

    @property
    def full_text(self) -> str:
        """Concatenates all segment text into a single coherent document."""
        return " ".join(seg.text.strip() for seg in self.segments if seg.text.strip())

    @property
    def text(self) -> str:
        """Alias for full_text."""
        return self.full_text

    @property
    def formatted_text(self) -> str:
        """Renders all segments with timestamps for single-pass LLM prompt ingestion."""
        lines = []
        for seg in self.segments:
            text = seg.text.strip()
            if text:
                lines.append(f"[{seg.start:.2f}s - {seg.end:.2f}s] {text}")
        return "\n".join(lines)

    @property
    def words(self) -> list[WordTiming]:
        """Flattens all words across all transcript segments."""
        return [word for segment in self.segments for word in segment.words]

    def get_words_between(self, start_time: float, end_time: float) -> list[WordTiming]:
        """Filters all words that overlap with the provided time interval."""
        matched: list[WordTiming] = []
        for segment in self.segments:
            for word in segment.words:
                # Include word if it overlaps with [start_time, end_time]
                if word.end >= start_time and word.start <= end_time:
                    matched.append(word)
        return matched
