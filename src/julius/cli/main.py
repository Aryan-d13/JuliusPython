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
from julius.api.services.event_service import EventService
from julius.application.use_cases.analyze_transcript import AnalyzeTranscriptUseCase
from julius.application.use_cases.ingest_and_prepare_audio import (
    IngestAndPrepareAudioUseCase,
)
from julius.application.use_cases.render_clip import RenderClipUseCase
from julius.application.use_cases.transcribe_audio import TranscribeAudioUseCase
from julius.config.settings import get_settings
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.render import LayoutMode
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.audio.transcription_cache import TranscriptionCache
from julius.infrastructure.audio.whisper_engine import WhisperEngine
from julius.infrastructure.media.render_engine import RenderError
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository
from julius.workers.worker_pool import WorkerPool

app = typer.Typer(
    name="julius",
    help="Julius Autonomous AI Video Automation Platform CLI",
    add_completion=False,
)
worker_app = typer.Typer(help="Manage background workers and pool processing")
jobs_app = typer.Typer(help="Manage asynchronous jobs and lifecycle state")

app.add_typer(worker_app, name="worker")
app.add_typer(jobs_app, name="jobs")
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


# ==============================================================================
# Worker & Job Orchestration CLI Commands
# ==============================================================================


@worker_app.command("start")
def worker_start(
    download_workers: int = typer.Option(
        2, "--download-workers", help="Concurrent download workers"
    ),
    transcribe_workers: int = typer.Option(
        1, "--transcribe-workers", help="Concurrent Whisper transcription workers"
    ),
    analyze_workers: int = typer.Option(
        4, "--analyze-workers", help="Concurrent Gemini analysis workers"
    ),
    render_workers: int = typer.Option(
        1, "--render-workers", help="Concurrent video rendering workers"
    ),
    concurrency: int | None = typer.Option(
        None, "--concurrency", "-c", help="Legacy overall concurrency fallback"
    ),
    gpu_concurrency: int = typer.Option(
        1, "--gpu-concurrency", "-g", help="Maximum concurrent GPU rendering tasks"
    ),
    consumer_name: str | None = typer.Option(
        None, "--name", "-n", help="Unique worker consumer identifier"
    ),
    redis_url: str | None = typer.Option(None, "--redis-url", help="Redis connection URL"),
    db_url: str | None = typer.Option(None, "--db-url", help="Database connection URL"),
):
    """Starts the background pipeline worker pool to process queued video jobs."""
    settings = get_settings()
    actual_redis_url = redis_url or settings.redis_url
    actual_db_url = db_url or settings.database_url

    console.print(
        Panel(
            f"[bold green]Starting Julius Staged Worker Pool[/bold green]\n"
            f"Stages: [cyan]download={download_workers}, transcribe={transcribe_workers}, analyze={analyze_workers}, render={render_workers}[/cyan]\n"
            f"Redis: [yellow]{actual_redis_url}[/yellow] | DB: [yellow]{actual_db_url}[/yellow]",
            title="Worker Daemon",
            border_style="green",
        )
    )

    async def _run():
        repo = SqliteJobRepository(db_url=actual_db_url)
        await repo.init_db()

        queue = RedisTaskQueue(
            redis_url=actual_redis_url,
            consumer_name=consumer_name,
        )

        ingest_uc = IngestAndPrepareAudioUseCase()
        transcribe_uc = TranscribeAudioUseCase()
        analyze_uc = AnalyzeTranscriptUseCase()
        render_uc = RenderClipUseCase()
        event_service = EventService(settings=settings)

        pool = WorkerPool(
            queue=queue,
            repository=repo,
            download_concurrency=download_workers,
            transcribe_concurrency=transcribe_workers,
            analyze_concurrency=analyze_workers,
            render_concurrency=render_workers,
            concurrency=concurrency,
            gpu_concurrency=gpu_concurrency,
            ingest_use_case=ingest_uc,
            transcribe_use_case=transcribe_uc,
            analyze_use_case=analyze_uc,
            render_use_case=render_uc,
            settings=settings,
            event_service=event_service,
            staged=True,
        )

        await pool.start()
        pool.register_signal_handlers()

        console.print(
            "[bold green]Workers running. Press Ctrl+C to terminate cleanly.[/bold green]"
        )
        try:
            while not pool.stop_event.is_set():
                await asyncio.sleep(0.5)
        except (KeyboardInterrupt, asyncio.CancelledError):
            console.print(
                "\n[bold yellow]Termination requested. Shutting down worker pool...[/bold yellow]"
            )
        finally:
            await pool.stop()
            await queue.close()
            await repo.close()
            console.print("[bold green]Worker pool shutdown completed.[/bold green]")

    try:
        asyncio.run(_run())
    except (KeyboardInterrupt, SystemExit):
        pass
    except Exception as exc:
        console.print(f"[bold red]Worker pool failed to start:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


@jobs_app.command("list")
def jobs_list(
    status: str | None = typer.Option(
        None, "--status", "-s", help="Filter by JobStatus (e.g. QUEUED, COMPLETED)"
    ),
    limit: int = typer.Option(50, "--limit", "-l", help="Max jobs to fetch"),
    offset: int = typer.Option(0, "--offset", "-o", help="Query offset"),
    db_url: str | None = typer.Option(None, "--db-url", help="Database connection URL"),
):
    """Lists video processing jobs with optional status filter."""
    settings = get_settings()
    actual_db_url = db_url or settings.database_url

    filter_status = None
    if status is not None:
        try:
            filter_status = JobStatus(status.upper())
        except ValueError:
            console.print(
                f"[bold red]Invalid status:[/bold red] {status}. Choose from: {[s.value for s in JobStatus]}"
            )
            raise typer.Exit(code=1)

    async def _fetch():
        repo = SqliteJobRepository(db_url=actual_db_url)
        await repo.init_db()
        jobs = await repo.list_jobs(status=filter_status, limit=limit, offset=offset)
        total = await repo.count_jobs(status=filter_status)
        await repo.close()
        return jobs, total

    jobs, total = asyncio.run(_fetch())

    table = Table(
        title=f"Jobs (Total: {total}, Showing: {len(jobs)})",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("Job ID", style="cyan")
    table.add_column("Status", style="bold")
    table.add_column("Stage", style="white")
    table.add_column("Progress", style="yellow")
    table.add_column("Retries", style="magenta")
    table.add_column("Clips", style="green")
    table.add_column("Created", style="dim")

    for j in jobs:
        status_color = (
            "green"
            if j.status == JobStatus.COMPLETED
            else (
                "red"
                if j.status == JobStatus.FAILED
                else ("yellow" if j.status == JobStatus.CANCELLED else "cyan")
            )
        )
        table.add_row(
            j.id,
            f"[{status_color}]{j.status.value}[/{status_color}]",
            j.current_stage or "-",
            f"{j.stage_progress * 100:.0f}%",
            f"{j.retry_count}/{j.max_retries}",
            str(len(j.clips)),
            j.created_at.strftime("%Y-%m-%d %H:%M"),
        )

    console.print(table)


@jobs_app.command("status")
def jobs_status(
    job_id: str = typer.Argument(..., help="Job identifier to inspect"),
    db_url: str | None = typer.Option(None, "--db-url", help="Database connection URL"),
):
    """Shows detailed telemetry and metadata for a specific job."""
    settings = get_settings()
    actual_db_url = db_url or settings.database_url

    async def _get():
        repo = SqliteJobRepository(db_url=actual_db_url)
        await repo.init_db()
        job = await repo.get_by_id(job_id)
        await repo.close()
        return job

    job = asyncio.run(_get())
    if job is None:
        console.print(f"[bold red]Job not found:[/bold red] {job_id}")
        raise typer.Exit(code=1)

    table = Table(title=f"Job Details: {job.id}", show_header=True, header_style="bold magenta")
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="green")

    status_color = (
        "green"
        if job.status == JobStatus.COMPLETED
        else ("red" if job.status == JobStatus.FAILED else "cyan")
    )
    table.add_row("Status", f"[{status_color}]{job.status.value}[/{status_color}]")
    table.add_row("Current Stage", job.current_stage or "None")
    table.add_row("Stage Progress", f"{job.stage_progress * 100:.1f}%")
    table.add_row("Source", job.source_url or job.local_source_path or "None")
    table.add_row("Retries", f"{job.retry_count} / {job.max_retries}")
    table.add_row("Cancellation Requested", str(job.cancellation_requested))
    table.add_row("Created At", job.created_at.isoformat())
    table.add_row("Updated At", job.updated_at.isoformat())
    table.add_row("Completed At", job.completed_at.isoformat() if job.completed_at else "-")
    if job.error_message:
        table.add_row("Error", f"[bold red]{job.error_message}[/bold red]")
    if job.error_details:
        table.add_row("Error Details", json.dumps(job.error_details, indent=2))
    table.add_row("Clip Candidates Extracted", str(len(job.clip_candidates)))
    table.add_row("Rendered Clips Count", str(len(job.rendered_clips)))
    if job.rendered_clips:
        clip_paths = [c.get("video_path") for c in job.rendered_clips if "video_path" in c]
        table.add_row("Rendered Videos", "\n".join(str(p) for p in clip_paths))

    console.print(table)


@jobs_app.command("cancel")
def jobs_cancel(
    job_id: str = typer.Argument(..., help="Job identifier to cancel"),
    db_url: str | None = typer.Option(None, "--db-url", help="Database connection URL"),
):
    """Requests cancellation of a pending or active job."""
    settings = get_settings()
    actual_db_url = db_url or settings.database_url

    async def _cancel():
        repo = SqliteJobRepository(db_url=actual_db_url)
        await repo.init_db()
        job = await repo.get_by_id(job_id)
        if job is None:
            await repo.close()
            return None, "Job not found"
        if job.status.is_terminal:
            await repo.close()
            return None, f"Cannot cancel job in terminal status {job.status.value}"

        job.request_cancellation()
        await repo.update(job)
        await repo.close()
        return job, None

    job, err = asyncio.run(_cancel())
    if err:
        console.print(f"[bold red]Cancellation error:[/bold red] {err}")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"[bold yellow]Job {job_id} cancellation requested.[/bold yellow]\n"
            f"Current status: [cyan]{job.status.value}[/cyan]",
            title="Cancellation Submitted",
            border_style="yellow",
        )
    )


@jobs_app.command("retry")
def jobs_retry(
    job_id: str = typer.Argument(..., help="Failed job identifier to retry"),
    redis_url: str | None = typer.Option(None, "--redis-url", help="Redis connection URL"),
    db_url: str | None = typer.Option(None, "--db-url", help="Database connection URL"),
):
    """Resets a failed job to QUEUED and re-submits it to the processing queue."""
    settings = get_settings()
    actual_redis_url = redis_url or settings.redis_url
    actual_db_url = db_url or settings.database_url

    async def _retry():
        repo = SqliteJobRepository(db_url=actual_db_url)
        await repo.init_db()
        job = await repo.get_by_id(job_id)
        if job is None:
            await repo.close()
            return None, "Job not found"

        try:
            job.reset_for_retry()
        except ValueError as e:
            await repo.close()
            return None, str(e)

        await repo.update(job)
        await repo.close()

        queue = RedisTaskQueue(redis_url=actual_redis_url)
        await queue.enqueue_job(job_id=job.id, priority=0, retry_count=job.retry_count)
        await queue.close()
        return job, None

    job, err = asyncio.run(_retry())
    if err:
        console.print(f"[bold red]Retry error:[/bold red] {err}")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"[bold green]Job {job_id} successfully re-enqueued for execution![/bold green]\n"
            f"New status: [cyan]{job.status.value}[/cyan] | Retry attempt: [magenta]{job.retry_count}/{job.max_retries}[/magenta]",
            title="Job Re-enqueued",
            border_style="green",
        )
    )


@jobs_app.command("queue-health")
def jobs_queue_health(
    redis_url: str | None = typer.Option(None, "--redis-url", help="Redis connection URL"),
):
    """Displays health, pending messages, DLQ count, and registered workers from Redis."""
    settings = get_settings()
    actual_redis_url = redis_url or settings.redis_url

    async def _health():
        queue = RedisTaskQueue(redis_url=actual_redis_url)
        health = await queue.get_queue_health()
        await queue.close()
        return health

    try:
        health = asyncio.run(_health())
    except Exception as exc:
        console.print(f"[bold red]Failed to query Redis health:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    table = Table(title="Redis Task Queue Health", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Primary Stream", health["stream_key"])
    table.add_row("Consumer Group", health["group_name"])
    table.add_row("Queued Tasks (Length)", str(health["stream_length"]))
    table.add_row("Pending Unacked Tasks", str(health["pending_count"]))
    table.add_row("Dead-Letter Queue Key", health["dlq_key"])
    table.add_row("Dead-Letter Count", str(health["dlq_length"]))
    table.add_row("Active Workers Online", str(health["active_worker_count"]))

    console.print(table)


@jobs_app.command("submit")
def jobs_submit(
    source: str = typer.Argument(..., help="Path to video file or YouTube URL"),
    job_id: str | None = typer.Option(None, "--job-id", "-j", help="Custom job identifier"),
    priority: int = typer.Option(0, "--priority", "-p", help="Job priority"),
    user_id: str = typer.Option("cli-operator", "--user-id", "-u", help="Owner user ID for the job"),
    redis_url: str | None = typer.Option(None, "--redis-url", help="Redis connection URL"),
    db_url: str | None = typer.Option(None, "--db-url", help="Database connection URL"),
):
    """Submits a video processing job to the queue and persists initial state."""
    from uuid import uuid4

    settings = get_settings()
    actual_redis_url = redis_url or settings.redis_url
    actual_db_url = db_url or settings.database_url
    active_job_id = job_id or f"job-{uuid4().hex[:10]}"

    is_url = source.startswith(("http://", "https://"))
    job = JobEntity(
        id=active_job_id,
        user_id=user_id,
        source_url=source if is_url else None,
        local_source_path=None if is_url else str(Path(source).resolve()),
        status=JobStatus.QUEUED,
        current_stage="QUEUED",
    )

    async def _submit():
        repo = SqliteJobRepository(db_url=actual_db_url)
        await repo.init_db()
        await repo.create(job)
        await repo.close()

        queue = RedisTaskQueue(redis_url=actual_redis_url)
        await queue.enqueue_job(job_id=active_job_id, priority=priority)
        await queue.close()

    try:
        asyncio.run(_submit())
    except Exception as exc:
        console.print(f"[bold red]Failed to submit job:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(
        Panel(
            f"[bold green]Job successfully submitted to processing queue![/bold green]\n"
            f"Job ID: [cyan]{active_job_id}[/cyan]\n"
            f"Source: [white]{source}[/white]\n"
            f"Run [bold cyan]julius worker start[/bold cyan] to process.",
            title="Job Enqueued",
            border_style="green",
        )
    )


if __name__ == "__main__":
    app()
