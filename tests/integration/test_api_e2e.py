"""End-to-End Integration Tests for Julius REST API and Event Streaming Pipeline."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from julius.api.dependencies import set_app_dependencies
from julius.api.main import create_app
from julius.api.services.event_service import EventService
from julius.application.use_cases.analyze_transcript import AnalysisResult
from julius.application.use_cases.ingest_and_prepare_audio import IngestionResult
from julius.application.use_cases.render_clip import RenderResult
from julius.application.use_cases.transcribe_audio import TranscriptionResult
from julius.config.settings import Settings
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.media import MediaProbeResult
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.infrastructure.audio.extractor import LoudnessMetrics
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository
from julius.workers.worker import JobWorker


@pytest.mark.asyncio
async def test_api_e2e_submit_process_stream_and_retrieve_results(tmp_path: Path):
    """End-to-end integration test: Submit via API -> Process via Worker -> Stream Events -> Retrieve Results."""
    stream_key = f"julius:stream:e2e:{uuid.uuid4().hex}"
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/e2e.db")
    queue = RedisTaskQueue(stream_key=stream_key)
    await repo.init_db()
    await queue.ensure_group_exists()
    set_app_dependencies(repo=repo, queue=queue)

    # Prepare dummy files for worker outputs
    dummy_source = tmp_path / "source.mp4"
    dummy_source.write_bytes(b"dummy source video content")
    dummy_audio = tmp_path / "audio.wav"
    dummy_audio.write_bytes(b"dummy wav audio content")
    rendered_mp4 = tmp_path / "clip_0.mp4"
    rendered_mp4.write_bytes(b"rendered-clip-mp4-data")
    rendered_thumb = tmp_path / "clip_0.webp"
    rendered_thumb.write_bytes(b"rendered-thumb-webp-data")

    # Mock use cases for deterministic pipeline execution
    mock_ingest = AsyncMock()
    mock_transcribe = AsyncMock()
    mock_analyze = AsyncMock()
    mock_render = AsyncMock()

    probe = MediaProbeResult(
        duration=15.0,
        width=1920,
        height=1080,
        fps=30.0,
        video_codec="h264",
        audio_codec="aac",
        audio_sample_rate=16000,
        audio_channels=1,
    )
    mock_ingest.execute.return_value = IngestionResult(
        job_id="job-e2e",
        source_path=dummy_source,
        sha256="abc123sha",
        probe=probe,
        audio_wav_path=dummy_audio,
        loudness=LoudnessMetrics(integrated_loudness=-16.0, true_peak=-1.0, loudness_range=3.0),
    )

    words = [WordTiming(word="Julius", start=0.0, end=1.0, probability=0.99)]
    segments = [TranscriptSegment(id=0, start=0.0, end=1.0, text="Julius", words=words)]
    transcript = TranscriptEntity(text="Julius", segments=segments, language="en", duration=15.0)
    mock_transcribe.execute.return_value = TranscriptionResult(
        job_id="job-e2e",
        transcript=transcript,
        cached=False,
        execution_time_seconds=0.2,
        device_used="cpu",
        detected_language="en",
    )

    candidate = ClipCandidate(
        id="clip-e2e-01",
        job_id="job-e2e",
        start_time=0.0,
        end_time=10.0,
        title="Julius E2E Test Clip",
        hook="Experience the fastest AI video pipeline",
        virality_score=95,
        rationale="Strong opening statement with high virality prediction",
    )
    mock_analyze.execute.return_value = AnalysisResult(
        job_id="job-e2e",
        candidates=[candidate],
        total_candidates=1,
        provider_used="gemini",
        model_used="gemini-2.5-flash",
        execution_time_seconds=0.8,
    )

    mock_render.execute.return_value = RenderResult(
        clip_id="clip-e2e-01",
        video_path=rendered_mp4,
        thumbnail_path=rendered_thumb,
        duration=10.0,
        width=1080,
        height=1920,
        render_time_seconds=1.2,
        encoder_used="libx264",
    )

    # Instantiate worker
    event_service = EventService(settings=settings)
    worker = JobWorker(
        worker_id="worker-e2e-1",
        queue=queue,
        repository=repo,
        ingest_use_case=mock_ingest,
        transcribe_use_case=mock_transcribe,
        analyze_use_case=mock_analyze,
        render_use_case=mock_render,
        event_service=event_service,
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Step 1: Submit video via POST /api/v1/jobs
        submit_res = await client.post(
            "/api/v1/jobs",
            json={"source_url": "https://www.youtube.com/watch?v=sampleE2E", "priority": 1},
        )
        assert submit_res.status_code == 201
        job_data = submit_res.json()
        job_id = job_data["id"]
        assert job_data["status"] in ("PENDING", "QUEUED")

        # Step 2: Subscribe to SSE generator
        sse_gen = event_service.subscribe_sse_stream(job_id=job_id, repository=repo)
        snapshot_msg = await anext(sse_gen)
        assert "event: SNAPSHOT" in snapshot_msg
        assert ('"status": "PENDING"' in snapshot_msg or '"status": "QUEUED"' in snapshot_msg)

        # Step 3: Run execution cycle of worker
        if hasattr(queue, "dequeue_stage_message"):
            for stg in ("download", "transcribe", "analyze", "render"):
                processed = await worker.process_stage_job(stage=stg, timeout_seconds=5)
                assert processed is True
        else:
            processed = await worker.process_one_job(timeout_seconds=5)
            assert processed is True

        # Step 4: Verify terminal state via API
        status_res = await client.get(f"/api/v1/jobs/{job_id}")
        assert status_res.status_code == 200
        completed_job = status_res.json()
        assert completed_job["status"] == "COMPLETED"
        assert "rendered" in completed_job["current_stage"].lower()
        assert completed_job["stage_progress"] == 1.0

        # Step 5: Read SSE terminal event
        terminal_event = None
        for _ in range(10):
            msg = await anext(sse_gen)
            if "event: COMPLETED" in msg or "event: END" in msg:
                terminal_event = msg
                break

        assert terminal_event is not None

        # Step 6: Retrieve results via GET /api/v1/jobs/{job_id}/results
        results_res = await client.get(f"/api/v1/jobs/{job_id}/results")
        assert results_res.status_code == 200
        results_data = results_res.json()
        assert results_data["status"] == "COMPLETED"
        assert len(results_data["candidates"]) == 1
        assert results_data["candidates"][0]["id"] == "clip-e2e-01"
        assert len(results_data["rendered_clips"]) == 1

        # Step 7: Stream rendered MP4 clip binary
        video_res = await client.get(f"/api/v1/jobs/{job_id}/clips/clip-e2e-01/video")
        assert video_res.status_code == 200
        assert video_res.content == b"rendered-clip-mp4-data"
        assert video_res.headers["content-type"] == "video/mp4"

        # Step 8: Stream rendered thumbnail
        thumb_res = await client.get(f"/api/v1/jobs/{job_id}/clips/clip-e2e-01/thumbnail")
        assert thumb_res.status_code == 200
        assert thumb_res.content == b"rendered-thumb-webp-data"
        assert thumb_res.headers["content-type"] == "image/webp"

    await sse_gen.aclose()
    await event_service.close()
    await queue.close()
    await repo.close()
