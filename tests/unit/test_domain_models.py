"""Unit tests for Julius Domain Models.

Enforces TDD: Tests are authored to establish behavioral contracts
before production model implementations are finalized.
"""

from datetime import datetime

import pytest
from pydantic import ValidationError

from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.media import MediaProbeResult
from julius.domain.models.render import LayoutMode, RenderPlan, SubtitleStyle
from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)


class TestJobEntity:
    def test_job_entity_creation_defaults(self):
        job = JobEntity(
            id="job-123",
            user_id="user-123",
            source_url="https://youtube.com/watch?v=sample123",
        )
        assert job.id == "job-123"
        assert job.user_id == "user-123"
        assert job.source_url == "https://youtube.com/watch?v=sample123"
        assert job.status == JobStatus.PENDING
        assert job.stage_progress == 0.0
        assert job.error_message is None
        assert isinstance(job.created_at, datetime)
        assert isinstance(job.updated_at, datetime)
        assert job.clips == []

    def test_job_state_transitions(self):
        job = JobEntity(id="job-123", user_id="user-123", source_url="https://example.com/video.mp4")

        job.transition_to(JobStatus.INGESTING, progress=0.1)
        assert job.status == JobStatus.INGESTING
        assert job.stage_progress == 0.1

        job.transition_to(JobStatus.TRANSCRIBING, progress=0.3)
        assert job.status == JobStatus.TRANSCRIBING

        job.transition_to(JobStatus.ANALYZING, progress=0.6)
        assert job.status == JobStatus.ANALYZING

        job.transition_to(JobStatus.RENDERING, progress=0.8)
        assert job.status == JobStatus.RENDERING

        job.transition_to(JobStatus.COMPLETED, progress=1.0)
        assert job.status == JobStatus.COMPLETED
        assert job.stage_progress == 1.0

    def test_job_failure_transition_records_error(self):
        job = JobEntity(id="job-123", user_id="user-123", source_url="https://example.com/video.mp4")
        job.mark_failed("Network timeout during download")
        assert job.status == JobStatus.FAILED
        assert job.error_message == "Network timeout during download"

    def test_invalid_state_transition_raises_error(self):
        job = JobEntity(id="job-123", user_id="user-123", source_url="https://example.com/video.mp4")

        # Invalid direct jump
        with pytest.raises(ValueError, match="Invalid state transition"):
            job.transition_to(JobStatus.COMPLETED)

        # Transition properly to terminal state
        job.transition_to(JobStatus.INGESTING)
        job.transition_to(JobStatus.TRANSCRIBING)
        job.transition_to(JobStatus.ANALYZING)
        job.transition_to(JobStatus.RENDERING)
        job.transition_to(JobStatus.COMPLETED)

        # Cannot transition out of terminal state COMPLETED
        with pytest.raises(ValueError, match="Cannot transition from terminal state"):
            job.transition_to(JobStatus.INGESTING)


class TestMediaProbeResult:
    def test_media_probe_valid_landscape(self):
        probe = MediaProbeResult(
            duration=120.5,
            width=1920,
            height=1080,
            fps=30.0,
            video_codec="h264",
            audio_codec="aac",
            audio_sample_rate=48000,
            audio_channels=2,
            bitrate=5000000,
        )
        assert probe.duration == 120.5
        assert probe.is_vertical is False
        assert probe.aspect_ratio == pytest.approx(16 / 9, 0.01)

    def test_media_probe_valid_vertical(self):
        probe = MediaProbeResult(
            duration=45.0,
            width=1080,
            height=1920,
            fps=60.0,
            video_codec="h264",
            audio_codec="aac",
            audio_sample_rate=44100,
            audio_channels=2,
            bitrate=8000000,
        )
        assert probe.is_vertical is True
        assert probe.aspect_ratio == pytest.approx(9 / 16, 0.01)

    def test_media_probe_validation_bounds(self):
        with pytest.raises(ValidationError):
            MediaProbeResult(
                duration=-10.0,  # Invalid negative duration
                width=1920,
                height=1080,
                fps=30.0,
                video_codec="h264",
            )


class TestTranscriptModels:
    def test_word_timing_valid(self):
        word = WordTiming(word="hello", start=1.0, end=1.5, probability=0.98)
        assert word.word == "hello"
        assert word.duration == pytest.approx(0.5, 0.01)

    def test_word_timing_invalid_order(self):
        with pytest.raises(ValidationError):
            WordTiming(word="broken", start=2.5, end=1.0)

    def test_transcript_entity_helpers(self):
        w1 = WordTiming(word="The", start=0.0, end=0.2)
        w2 = WordTiming(word="future", start=0.2, end=0.6)
        w3 = WordTiming(word="of", start=0.6, end=0.8)
        w4 = WordTiming(word="video", start=0.8, end=1.2)

        seg = TranscriptSegment(
            id=0, start=0.0, end=1.2, text="The future of video", words=[w1, w2, w3, w4]
        )
        transcript = TranscriptEntity(language="en", duration=1.2, segments=[seg])

        assert transcript.full_text == "The future of video"
        assert transcript.formatted_text == "[0.00s - 1.20s] The future of video"
        words_in_range = transcript.get_words_between(0.1, 0.7)
        assert [w.word for w in words_in_range] == ["The", "future", "of"]


class TestClipCandidate:
    def test_clip_candidate_valid(self):
        clip = ClipCandidate(
            id="clip-001",
            job_id="job-123",
            start_time=15.0,
            end_time=45.0,
            title="The Future of Autonomous AI",
            hook="You won't believe how models learn video in 2026.",
            virality_score=94,
            rationale="High emotional tension and curiosity gap in opening sentence.",
            tags=["#ai", "#technology", "#future"],
        )
        assert clip.duration == 30.0
        assert clip.selected_for_render is True
        assert clip.virality_score == 94

    def test_clip_candidate_invalid_duration(self):
        with pytest.raises(ValidationError):
            ClipCandidate(
                id="clip-002",
                job_id="job-123",
                start_time=50.0,
                end_time=40.0,  # End before start
                title="Invalid Clip",
                hook="Test hook",
                virality_score=80,
                rationale="Test",
            )

    def test_clip_candidate_virality_score_bounds(self):
        with pytest.raises(ValidationError):
            ClipCandidate(
                id="clip-003",
                job_id="job-123",
                start_time=10.0,
                end_time=30.0,
                title="Out of Bounds",
                hook="Test hook",
                virality_score=150,  # > 100
                rationale="Test",
            )


class TestRenderPlanAndSubtitleStyle:
    def test_subtitle_style_defaults(self):
        style = SubtitleStyle()
        assert style.font_name == "Inter"
        assert style.font_size == 54
        assert style.uppercase is True
        assert style.outline_width == 3

    def test_render_plan_creation(self):
        plan = RenderPlan(
            clip_id="clip-001",
            source_video_path="/tmp/julius/source.mp4",
            output_video_path="/tmp/julius/output.mp4",
            start_time=10.0,
            end_time=40.0,
            layout=LayoutMode.BLURRED_BACKGROUND,
        )
        assert plan.clip_id == "clip-001"
        assert plan.target_width == 1080
        assert plan.target_height == 1920
        assert plan.layout == LayoutMode.BLURRED_BACKGROUND
        assert plan.use_hardware_accel is True
