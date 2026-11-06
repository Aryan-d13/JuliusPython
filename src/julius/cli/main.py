"""Julius CLI Command Interface.

Provides terminal operators with commands to ingest media, inspect metadata,
and run video automation pipelines directly from the command line.
"""

import asyncio

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from julius import __version__
from julius.application.use_cases.ingest_and_prepare_audio import (
    IngestAndPrepareAudioUseCase,
)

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
    job_id: str | None = typer.Option(
        None, "--job-id", "-j", help="Custom job identifier"
    ),
):
    """Ingests media, probes container streams, and generates a normalized 16kHz WAV."""
    console.print(f"[bold blue]Processing media source:[/bold blue] {source}")

    use_case = IngestAndPrepareAudioUseCase()

    with console.status(
        "[bold green]Executing ingestion and audio normalization...[/bold green]"
    ):
        try:
            result = asyncio.run(use_case.execute(source=source, job_id=job_id))
        except Exception as exc:
            console.print(f"[bold red]Ingestion failed:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc

    # Render results table
    table = Table(
        title="Media Ingestion Metadata", show_header=True, header_style="bold magenta"
    )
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
    table.add_row(
        "Orientation", "Vertical (9:16)" if result.probe.is_vertical else "Landscape"
    )
    table.add_row(
        "Integrated Loudness", f"{result.loudness.integrated_loudness:.1f} LUFS"
    )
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


if __name__ == "__main__":
    app()
