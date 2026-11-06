"""Julius CLI Command Interface.

Provides terminal operators with commands to ingest media, inspect metadata,
transcribe speech with word-level alignment, and run video automation pipelines.
"""

import asyncio
import json
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from julius import __version__
from julius.application.use_cases.analyze_transcript import AnalyzeTranscriptUseCase
from julius.application.use_cases.ingest_and_prepare_audio import (
    IngestAndPrepareAudioUseCase,
)
from julius.application.use_cases.render_clip import RenderClipUseCase
from julius.application.use_cases.transcribe_audio import TranscribeAudioUseCase
from julius.config.settings import get_settings
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.render import LayoutMode
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.audio.transcription_cache import TranscriptionCache
from julius.infrastructure.audio.whisper_engine import WhisperEngine
from julius.infrastructure.media.render_engine import RenderError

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


@app.command()
def analyze(
    transcript_path: str = typer.Argument(..., help="Path to transcript JSON file"),
    provider: str | None = typer.Option(
        None, "--provider", "-p", help="LLM provider (gemini, openai)"
    ),
    max_clips: int = typer.Option(5, "--max-clips", "-c", help="Maximum clips to extract"),
    min_duration: float = typer.Option(
        30.0, "--min-duration", help="Minimum clip duration in seconds"
    ),
    max_duration: float = typer.Option(
        60.0, "--max-duration", help="Maximum clip duration in seconds"
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Optional output JSON path for clips"
    ),
    job_id: str | None = typer.Option(None, "--job-id", "-j", help="Custom job identifier"),
):
    """Analyzes a transcript with LLMs to discover and score viral short-form clip candidates."""
    resolved_path = Path(transcript_path).resolve()
    if not resolved_path.exists():
        console.print(f"[bold red]Transcript file not found:[/bold red] {resolved_path}")
        raise typer.Exit(code=1)

    settings = get_settings()
    target_provider = provider or settings.llm_provider
    console.print(
        f"[bold blue]Starting semantic content analysis:[/bold blue] {resolved_path.name}"
    )
    console.print(
        f"Provider: [cyan]{target_provider}[/cyan] | Max Clips: [cyan]{max_clips}[/cyan] | Duration: [cyan]{min_duration:.0f}s - {max_duration:.0f}s[/cyan]"
    )

    use_case = AnalyzeTranscriptUseCase(provider=target_provider)

    with console.status(
        f"[bold green]Extracting viral clips using {target_provider}...[/bold green]"
    ):
        try:
            result = asyncio.run(
                use_case.execute(
                    transcript_source=resolved_path,
                    job_id=job_id,
                    max_clips=max_clips,
                    min_duration_seconds=min_duration,
                    max_duration_seconds=max_duration,
                )
            )
        except Exception as exc:
            console.print(f"[bold red]Semantic analysis failed:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc

    if not result.candidates:
        console.print(
            "[bold yellow]No clip candidates met the criteria or duration thresholds.[/bold yellow]"
        )
        return

    # Render summary table
    table = Table(
        title=f"Discovered Viral Clip Candidates ({len(result.candidates)})",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("#", style="cyan", width=3)
    table.add_column("Title", style="bold white")
    table.add_column("Timestamps", style="yellow")
    table.add_column("Duration", style="green", width=9)
    table.add_column("Virality", style="bold red", width=9)
    table.add_column("Completeness", style="cyan", width=12)
    table.add_column("Category", style="magenta")

    for i, clip in enumerate(result.candidates, 1):
        table.add_row(
            str(i),
            clip.title,
            f"{clip.start_time:.1f}s - {clip.end_time:.1f}s",
            f"{clip.duration:.1f}s",
            f"{clip.virality_score}/100",
            f"{clip.completeness_score}/10",
            clip.category.upper(),
        )

    console.print(table)

    # Detailed hooks panel
    for i, clip in enumerate(result.candidates, 1):
        content_box = (
            f'[bold yellow]Hook:[/bold yellow] "{clip.hook}"\n\n'
            f"[bold cyan]Rationale:[/bold cyan] {clip.rationale}\n"
            f"[bold green]Tags:[/bold green] {' '.join(clip.tags)}"
        )
        console.print(
            Panel(
                content_box,
                title=f"Clip #{i}: {clip.title} (Score: {clip.virality_score})",
                border_style="blue",
            )
        )

    # Save output JSON
    out_json = output or resolved_path.with_name(f"{resolved_path.stem}_clips.json")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    serialized = [c.model_dump() for c in result.candidates]
    out_json.write_text(json.dumps(serialized, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(
        f"[bold green]Exported {len(result.candidates)} clip candidates to:[/bold green] {out_json}"
    )


@app.command()
def render(
    analysis_path: str = typer.Argument(..., help="Path to clips JSON file (from julius analyze)"),
    source_video: str = typer.Option(..., "--source-video", "-s", help="Path to source video file"),
    transcript_path: Path | None = typer.Option(
        None, "--transcript", "-t", help="Optional transcript JSON path to burn subtitles"
    ),
    output_dir: Path | None = typer.Option(
        None, "--output-dir", "-o", help="Directory to save rendered MP4 clips"
    ),
    layout: str = typer.Option(
        "blurred_background",
        "--layout",
        "-l",
        help="Layout preset (blurred_background, center_crop, split_screen)",
    ),
    resolution: str = typer.Option(
        "1080p", "--resolution", "-r", help="Target resolution (1080p, 720p)"
    ),
    encoder: str = typer.Option(
        "auto", "--encoder", "-e", help="Encoder strategy (auto, nvenc, x264)"
    ),
    no_subtitles: bool = typer.Option(
        False, "--no-subtitles", help="Render without burning animated subtitles"
    ),
):
    """Renders selected clip candidates into vertical 9:16 short-form MP4 videos."""
    resolved_clips_path = Path(analysis_path).resolve()
    if not resolved_clips_path.exists():
        console.print(f"[bold red]Clips analysis file not found:[/bold red] {resolved_clips_path}")
        raise typer.Exit(code=1)

    resolved_source = Path(source_video).resolve()
    if not resolved_source.exists():
        console.print(f"[bold red]Source video file not found:[/bold red] {resolved_source}")
        raise typer.Exit(code=1)

    # 1. Parse Clip Candidates
    try:
        raw_data = json.loads(resolved_clips_path.read_text(encoding="utf-8"))
        if isinstance(raw_data, list):
            clips = [ClipCandidate.model_validate(item) for item in raw_data]
        elif isinstance(raw_data, dict):
            if "clips" in raw_data and isinstance(raw_data["clips"], list):
                clips = [ClipCandidate.model_validate(item) for item in raw_data["clips"]]
            else:
                clips = [ClipCandidate.model_validate(raw_data)]
        else:
            raise TypeError("Unrecognized clips file format")
    except Exception as exc:
        console.print(f"[bold red]Failed to parse clip candidates:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    if not clips:
        console.print("[bold yellow]No clip candidates found in analysis file.[/bold yellow]")
        return

    # 2. Parse Transcript if provided
    transcript: TranscriptEntity | None = None
    if transcript_path is not None:
        resolved_t = Path(transcript_path).resolve()
        if resolved_t.exists():
            try:
                t_data = json.loads(resolved_t.read_text(encoding="utf-8"))
                transcript = TranscriptEntity.model_validate(t_data)
            except (json.JSONDecodeError, OSError, ValueError) as exc:
                console.print(
                    f"[bold yellow]Warning: Failed to parse transcript JSON:[/bold yellow] {exc}"
                )

    # 3. Determine Layout & Resolution
    try:
        layout_mode = LayoutMode(layout.lower())
    except ValueError:
        layout_mode = LayoutMode.BLURRED_BACKGROUND

    if resolution.lower() == "720p":
        target_w, target_h = 720, 1280
    else:
        target_w, target_h = 1080, 1920

    use_hw = encoder.lower() != "x264"

    console.print(f"[bold blue]Rendering {len(clips)} Short-Form Video Clip(s)...[/bold blue]")
    console.print(
        f"Source: [cyan]{resolved_source.name}[/cyan] | Layout: [cyan]{layout_mode.value}[/cyan] | Resolution: [cyan]{target_w}x{target_h}[/cyan] | Subtitles: [cyan]{'Off' if no_subtitles else 'On'}[/cyan]"
    )

    use_case = RenderClipUseCase()
    rendered_results = []

    for i, clip in enumerate(clips, 1):
        with console.status(
            f"[bold green]Rendering clip {i}/{len(clips)}: {clip.title}...[/bold green]"
        ):
            try:
                res = asyncio.run(
                    use_case.execute(
                        source_video=resolved_source,
                        clip=clip,
                        transcript=transcript,
                        output_dir=output_dir,
                        layout=layout_mode,
                        target_width=target_w,
                        target_height=target_h,
                        use_hardware_accel=use_hw,
                        generate_subtitles=not no_subtitles,
                    )
                )
                rendered_results.append(res)
            except (RenderError, OSError, ValueError) as exc:
                console.print(f"[bold red]Failed to render clip {clip.id}:[/bold red] {exc}")

    if not rendered_results:
        console.print("[bold red]Rendering failed for all candidates.[/bold red]")
        raise typer.Exit(code=1)

    # Summary table
    table = Table(title="Rendered Video Clips", show_header=True, header_style="bold magenta")
    table.add_column("Clip ID", style="cyan")
    table.add_column("Output File", style="bold green")
    table.add_column("Resolution", style="yellow")
    table.add_column("Duration", style="white")
    table.add_column("Render Time", style="green")
    table.add_column("Encoder", style="magenta")

    for r in rendered_results:
        table.add_row(
            r.clip_id,
            r.video_path.name,
            f"{r.width}x{r.height}",
            f"{r.duration:.1f}s",
            f"{r.render_time_seconds:.1f}s",
            r.encoder_used.upper(),
        )

    console.print(table)
    console.print(
        Panel(
            f"[bold green]Successfully rendered {len(rendered_results)} vertical video(s)![/bold green]\n"
            f"Output directory:\n[bold white]{rendered_results[0].video_path.parent}[/bold white]",
            title="Rendering Complete",
            border_style="green",
        )
    )


if __name__ == "__main__":
    app()
