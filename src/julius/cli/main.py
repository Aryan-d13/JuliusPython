"""Julius CLI Command Interface.

Provides terminal operators with commands to ingest media, inspect metadata,
transcribe speech with word-level alignment, and run video automation pipelines.
"""

import asyncio
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from julius import __version__
from julius.application.use_cases.ingest_and_prepare_audio import (
    IngestAndPrepareAudioUseCase,
)
from julius.application.use_cases.transcribe_audio import TranscribeAudioUseCase
from julius.config.settings import get_settings
from julius.infrastructure.audio.transcription_cache import TranscriptionCache
from julius.infrastructure.audio.whisper_engine import WhisperEngine

app = typer.Typer(
    name="julius",
    help="Julius Autonomous AI Video Automation Platform CLI",
    add_completion=False,
)
console = Console()


def version_callback(value: bool):
    if value:
        console.print(
            f"[bold cyan]Julius[/bold cyan] version [bold green]{__version__}[/bold green]"
        )
        raise typer.Exit()


@app.callback()
def main(
    version: bool | None = typer.Option(
        None,
        "--version",
        "-v",
        help="Show version and exit.",
        callback=version_callback,
        is_eager=True,
    ),
):
    """Julius AI Video Automation Platform."""


@app.command()
def ingest(
    source: str = typer.Argument(..., help="Path to local video file or YouTube URL"),
    job_id: str | None = typer.Option(None, "--job-id", "-j", help="Custom job identifier"),
):
    """Ingests media, probes container streams, and generates a normalized 16kHz WAV."""
    console.print(f"[bold blue]Processing media source:[/bold blue] {source}")

    use_case = IngestAndPrepareAudioUseCase()

    with console.status("[bold green]Executing ingestion and audio normalization...[/bold green]"):
        try:
            result = asyncio.run(use_case.execute(source=source, job_id=job_id))
        except Exception as exc:
            console.print(f"[bold red]Ingestion failed:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc

    # Render results table
    table = Table(title="Media Ingestion Metadata", show_header=True, header_style="bold magenta")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Job ID", result.job_id)
    table.add_row("Source Path", str(result.source_path))
    table.add_row("SHA-256", f"{result.sha256[:16]}...{result.sha256[-8:]}")
    table.add_row("Resolution", f"{result.probe.width}x{result.probe.height}")
    table.add_row("Duration", f"{result.probe.duration:.2f} seconds")
    table.add_row("FPS", f"{result.probe.fps:.2f}")
    table.add_row("Video Codec", result.probe.video_codec)
    table.add_row("Audio Codec", str(result.probe.audio_codec))
    table.add_row("Sample Rate", f"{result.probe.audio_sample_rate} Hz")
    table.add_row("Orientation", "Vertical (9:16)" if result.probe.is_vertical else "Landscape")
    table.add_row("Integrated Loudness", f"{result.loudness.integrated_loudness:.1f} LUFS")
    table.add_row("True Peak", f"{result.loudness.true_peak:.1f} dBTP")
    table.add_row("Normalized WAV", str(result.audio_wav_path))

    console.print(table)
    console.print(
        Panel(
            f"[bold green]Media Ingestion Successful[/bold green]\n"
            f"Normalized audio track ready for transcription at:\n"
            f"[bold white]{result.audio_wav_path}[/bold white]",
            title="Ingestion Pipeline Complete",
            border_style="green",
        )
    )


@app.command()
def transcribe(
    audio_path: str = typer.Argument(..., help="Path to normalized WAV or media file"),
    model: str | None = typer.Option(
        None, "--model", "-m", help="Whisper model (default: large-v3-turbo)"
    ),
    language: str | None = typer.Option(
        "auto", "--language", "-l", help="Language code (e.g. en, hi, auto)"
    ),
    device: str | None = typer.Option(
        None, "--device", "-d", help="Execution device (cuda, cpu, auto)"
    ),
    output: Path | None = typer.Option(None, "--output", "-o", help="Optional output JSON path"),
    force: bool = typer.Option(
        False, "--force", "-f", help="Force re-transcription bypassing cache"
    ),
    job_id: str | None = typer.Option(None, "--job-id", "-j", help="Custom job identifier"),
):
    """Transcribes audio with word-level timestamps using Whisper (default: large-v3-turbo)."""
    settings = get_settings()
    target_model = model or settings.whisper_model
    target_device = device or settings.whisper_device
    target_lang = None if language in (None, "auto", "") else language.strip().lower()

    resolved_audio = Path(audio_path).resolve()
    if not resolved_audio.exists():
        console.print(f"[bold red]Audio file not found:[/bold red] {resolved_audio}")
        raise typer.Exit(code=1)

    console.print(f"[bold blue]Starting transcription:[/bold blue] {resolved_audio.name}")
    console.print(
        f"Model: [cyan]{target_model}[/cyan] | Device: [cyan]{target_device}[/cyan] | Language: [cyan]{language}[/cyan]"
    )

    engine = WhisperEngine(
        model_name=target_model,
        device=target_device,
        compute_type=settings.whisper_compute_type,
        beam_size=settings.whisper_beam_size,
        vad_filter=settings.whisper_vad_enabled,
    )
    cache = TranscriptionCache(cache_dir=settings.temp_dir / "cache" / "transcripts")
    use_case = TranscribeAudioUseCase(transcription_service=engine, cache=cache)

    with console.status(f"[bold green]Running transcription with {target_model}...[/bold green]"):
        try:
            result = asyncio.run(
                use_case.execute(
                    audio_path=resolved_audio,
                    job_id=job_id,
                    language=target_lang,
                    force_refresh=force,
                )
            )
        except Exception as exc:
            console.print(f"[bold red]Transcription failed:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc

    # Save output JSON
    out_json = output or resolved_audio.with_suffix(".transcript.json")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(result.transcript.model_dump_json(indent=2), encoding="utf-8")

    # Render results table
    table = Table(title="Transcription Metrics", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Job ID", result.job_id)
    table.add_row("Model", target_model)
    table.add_row("Device Used", result.device_used.upper())
    table.add_row("Cached", "Yes (0.0s)" if result.cached else "No (Fresh inference)")
    table.add_row("Detected Language", result.detected_language)
    if result.language_probability:
        table.add_row("Language Confidence", f"{result.language_probability * 100:.1f}%")
    table.add_row("Audio Duration", f"{result.transcript.duration:.2f}s")
    table.add_row("Processing Time", f"{result.execution_time_seconds:.2f}s")
    if result.transcript.duration > 0 and result.execution_time_seconds > 0:
        rtf = result.execution_time_seconds / result.transcript.duration
        table.add_row("Real-Time Factor (RTF)", f"{rtf:.3f}x")
    table.add_row("Total Segments", str(len(result.transcript.segments)))
    table.add_row("Total Words", str(len(result.transcript.full_text.split())))
    table.add_row("Transcript JSON", str(out_json))

    console.print(table)

    # Transcript Preview Panel
    preview_text = result.transcript.full_text[:400] + (
        "..." if len(result.transcript.full_text) > 400 else ""
    )
    console.print(
        Panel(
            f"[bold white]{preview_text}[/bold white]",
            title="Transcript Preview",
            border_style="cyan",
        )
    )


if __name__ == "__main__":
    app()
