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
