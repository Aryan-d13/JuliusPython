"""Unit tests for Julius CLI command interface."""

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
    assert "audio_16k_normalized.wav" in result.stdout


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
