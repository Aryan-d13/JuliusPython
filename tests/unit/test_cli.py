"""Unit tests for Julius CLI command interface."""

import json
from pathlib import Path

from typer.testing import CliRunner

from julius.cli.main import app

runner = CliRunner()


def test_cli_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "Julius" in result.stdout
    assert "0.1.0" in result.stdout


def test_cli_ingest_command(sample_video_path: Path):
    result = runner.invoke(app, ["ingest", str(sample_video_path)])
    assert result.exit_code == 0
    assert "Media Ingestion Successful" in result.stdout
    assert "source" in result.stdout


def test_cli_transcribe_missing_file():
    result = runner.invoke(app, ["transcribe", "nonexistent_audio.wav"])
    assert result.exit_code == 1
    assert "Audio file not found" in result.stdout


def test_cli_transcribe_command_mocked(tmp_path: Path, monkeypatch):
    from unittest.mock import AsyncMock, patch

    from julius.application.use_cases.transcribe_audio import TranscriptionResult
    from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming

    fake_audio = tmp_path / "test.wav"
    fake_audio.write_bytes(b"RIFF" + b"\x00" * 40)

    mock_result = TranscriptionResult(
        job_id="test-job-cli",
        transcript=TranscriptEntity(
            language="en",
            duration=10.0,
            segments=[
                TranscriptSegment(
                    id=0,
                    start=0.0,
                    end=5.0,
                    text="Hello Julius CLI.",
                    words=[WordTiming(word="Hello", start=0.0, end=1.0)],
                )
            ],
        ),
        cached=False,
        execution_time_seconds=1.25,
        device_used="cuda",
        detected_language="en",
        language_probability=0.98,
    )

    with patch(
        "julius.application.use_cases.transcribe_audio.TranscribeAudioUseCase.execute",
        new_callable=AsyncMock,
        return_value=mock_result,
    ):
        out_json = tmp_path / "out.json"
        result = runner.invoke(app, ["transcribe", str(fake_audio), "--output", str(out_json)])
        assert result.exit_code == 0
        assert "Transcription Metrics" in result.stdout
        assert "CUDA" in result.stdout
        assert out_json.exists()


def test_cli_analyze_missing_file():
    result = runner.invoke(app, ["analyze", "nonexistent_transcript.json"])
    assert result.exit_code == 1
    assert "Transcript file not found" in result.stdout


def test_cli_analyze_command_mocked(tmp_path: Path):
    from unittest.mock import AsyncMock, patch

    from julius.application.use_cases.analyze_transcript import AnalysisResult
    from julius.domain.models.clip import ClipCandidate

    fake_transcript = tmp_path / "valid.transcript.json"
    fake_transcript.write_text(
        '{"language": "en", "duration": 40.0, "segments": []}', encoding="utf-8"
    )

    mock_analysis_result = AnalysisResult(
        job_id="job-cli-analysis",
        candidates=[
            ClipCandidate(
                id="clip-cli-01",
                job_id="job-cli-analysis",
                start_time=5.0,
                end_time=38.0,
                title="The Best AI CLI in the World",
                hook="You will not believe how fast Julius CLI extracts clips.",
                summary="Clip overview summary.",
                virality_score=97,
                completeness_score=10,
                category="insight",
                language="en",
                rationale="Incredible opening hook with strong delivery.",
                tags=["#julius", "#cli", "#ai"],
            )
        ],
        total_candidates=1,
        provider_used="gemini",
        model_used="gemini-2.0-flash",
        execution_time_seconds=1.45,
    )

    with patch(
        "julius.application.use_cases.analyze_transcript.AnalyzeTranscriptUseCase.execute",
        new_callable=AsyncMock,
        return_value=mock_analysis_result,
    ):
        out_clips = tmp_path / "clips.json"
        result = runner.invoke(app, ["analyze", str(fake_transcript), "--output", str(out_clips)])
        assert result.exit_code == 0
        assert "Discovered Viral Clip Candidates" in result.stdout
        assert "The Best AI CLI in the World" in result.stdout
        assert "97/100" in result.stdout
        assert out_clips.exists()


def test_cli_render_missing_analysis_file():
    result = runner.invoke(
        app, ["render", "nonexistent_analysis.json", "--source-video", "source.mp4"]
    )
    assert result.exit_code == 1
    assert "Clips analysis file not found" in result.stdout


def test_cli_render_command_mocked(tmp_path: Path):
    from unittest.mock import AsyncMock, patch

    from julius.application.use_cases.render_clip import RenderResult

    fake_source = tmp_path / "source.mp4"
    fake_source.write_bytes(b"\x00" * 1024)

    fake_analysis = tmp_path / "analysis.json"
    fake_analysis.write_text(
        json.dumps(
            [
                {
                    "id": "clip-cli-render-01",
                    "job_id": "job-render-cli",
                    "start_time": 0.0,
                    "end_time": 10.0,
                    "title": "CLI Render Test",
                    "hook": "Hook text",
                    "virality_score": 90,
                    "rationale": "Rationale",
                }
            ]
        ),
        encoding="utf-8",
    )

    fake_rendered_video = tmp_path / "clip-cli-render-01.mp4"
    fake_rendered_video.write_bytes(b"\x00" * 4096)

    mock_render_result = RenderResult(
        clip_id="clip-cli-render-01",
        video_path=fake_rendered_video,
        subtitle_path=None,
        thumbnail_path=None,
        duration=10.0,
        width=1080,
        height=1920,
        render_time_seconds=2.5,
        encoder_used="h264_nvenc",
    )

    with patch(
        "julius.application.use_cases.render_clip.RenderClipUseCase.execute",
        new_callable=AsyncMock,
        return_value=mock_render_result,
    ):
        result = runner.invoke(
            app,
            [
                "render",
                str(fake_analysis),
                "--source-video",
                str(fake_source),
                "--output-dir",
                str(tmp_path / "out"),
            ],
        )
        assert result.exit_code == 0
        assert "Rendered Video Clips" in result.stdout
        assert "1080x1920" in result.stdout
        assert "H264_NVENC" in result.stdout


def test_cli_jobs_submit_and_list_and_status(tmp_path: Path):
    db_file = tmp_path / "cli_test.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    # Submit job
    res_sub = runner.invoke(
        app,
        [
            "jobs",
            "submit",
            "https://youtube.com/watch?v=123",
            "--job-id",
            "job-cli-test-01",
            "--db-url",
            db_url,
        ],
    )
    assert res_sub.exit_code == 0
    assert "Job successfully submitted" in res_sub.stdout
    assert "job-cli-test-01" in res_sub.stdout

    # List jobs
    res_list = runner.invoke(app, ["jobs", "list", "--db-url", db_url])
    assert res_list.exit_code == 0
    assert "job-cli-tes" in res_list.stdout
    assert "PENDING" in res_list.stdout or "QUEUED" in res_list.stdout

    # Status of job
    res_stat = runner.invoke(app, ["jobs", "status", "job-cli-test-01", "--db-url", db_url])
    assert res_stat.exit_code == 0
    assert "job-cli-test-01" in res_stat.stdout
    assert "PENDING" in res_stat.stdout or "QUEUED" in res_stat.stdout


def test_cli_jobs_cancel_and_retry(tmp_path: Path):
    db_file = tmp_path / "cli_test_cancel.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    # Submit
    runner.invoke(
        app,
        [
            "jobs",
            "submit",
            "https://youtube.com/watch?v=123",
            "--job-id",
            "job-cli-cancel-01",
            "--db-url",
            db_url,
        ],
    )

    # Cancel
    res_cancel = runner.invoke(app, ["jobs", "cancel", "job-cli-cancel-01", "--db-url", db_url])
    assert res_cancel.exit_code == 0
    assert "cancellation requested" in res_cancel.stdout.lower()

    # Retry the cancelled job
    res_retry = runner.invoke(app, ["jobs", "retry", "job-cli-cancel-01", "--db-url", db_url])
    assert res_retry.exit_code == 0
    assert "successfully re-enqueued" in res_retry.stdout.lower()


def test_cli_jobs_queue_health():
    result = runner.invoke(app, ["jobs", "queue-health"])
    assert result.exit_code == 0
    assert "Redis Task Queue Health" in result.stdout
    assert "Primary Stream" in result.stdout
