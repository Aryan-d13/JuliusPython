"""End-to-End Pipeline Credit Integration Tests.

Validates the complete credit lifecycle across the API and Worker boundaries:
1. Two-phase hold at job submission (HTTP 402 rejection on insufficient balance).
2. Two-phase hold reservation creation and wallet balance transition (Available -> Reserved).
3. Automatic hold release on job cancellation.
4. Worker render stage progressive capture (10 credits per clip) and release of unrendered holds.
5. Direct multipart video upload credit gate with automatic temporary file cleanup on 402.
"""

import io
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from julius.api.dependencies import (
    get_current_user,
    reset_app_dependencies,
    set_app_dependencies,
)
from julius.api.main import create_app
from julius.application.use_cases.render_clip import RenderResult
from julius.config.settings import Settings
from julius.domain.models.billing import ReservationStatus, TransactionType
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.domain.models.user import UserEntity
from julius.domain.services.credit_service import CreditService
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import (
    SqliteBillingRepository,
    SqliteJobRepository,
)
from julius.workers.worker import JobWorker

TEST_USER = UserEntity(
    id="credit-test-user-402",
    email="credit-audit@julius.ai",
    full_name="Credit Audit User",
    is_active=True,
    is_verified=True,
)


def setup_credit_pipeline_app(tmp_path: Path):
    reset_app_dependencies()
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_credit_pipeline.db")
    queue = RedisTaskQueue(stream_key=f"test:stream:credit:{tmp_path.name}")
    billing_repo = SqliteBillingRepository(
        engine=repo._engine,
        session_factory=repo._session_factory,
    )
    set_app_dependencies(repo=repo, queue=queue, billing_repo=billing_repo)
    app.dependency_overrides[get_current_user] = lambda: TEST_USER
    credit_service = CreditService(billing_repo=billing_repo)
    return app, repo, queue, billing_repo, credit_service


@pytest.mark.asyncio
async def test_submit_job_insufficient_credits_returns_402(tmp_path: Path):
    """Submitting a job without credits must fail with HTTP 402 and structured error payload."""
    app, _, _, _, _ = setup_credit_pipeline_app(tmp_path)

    with TestClient(app) as client:
        payload = {
            "source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "target_clip_count": 5,
        }
        res = client.post("/api/v1/jobs", json=payload)
        assert res.status_code == 402
        data = res.json()
        assert data["error"]["code"] == "INSUFFICIENT_CREDITS"
        assert data["error"]["required"] == 50
        assert data["error"]["available"] == 0


@pytest.mark.asyncio
async def test_submit_job_with_sufficient_credits_holds_balance(tmp_path: Path):
    """Submitting a job with sufficient credits locks 10 credits/clip into reserved_balance."""
    app, repo, _, billing_repo, credit_service = setup_credit_pipeline_app(tmp_path)
    await repo.init_db()

    # Credit the user with 100 credits
    await credit_service.add_purchased_credits(
        user_id=TEST_USER.id,
        payment_id="pay_test_initial_100",
        amount=100,
        idempotency_key="test_idem_initial_100",
    )

    wallet_before = await credit_service.get_wallet(TEST_USER.id)
    assert wallet_before.available_balance == 100
    assert wallet_before.reserved_balance == 0

    with TestClient(app) as client:
        payload = {
            "source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "target_clip_count": 5,
        }
        res = client.post("/api/v1/jobs", json=payload)
        assert res.status_code == 201
        job_data = res.json()
        job_id = job_data["id"]

        # Check wallet after hold
        wallet_after = await credit_service.get_wallet(TEST_USER.id)
        assert wallet_after.available_balance == 50  # 100 - 50 held
        assert wallet_after.reserved_balance == 50   # 50 held

        # Check reservation entity
        resv = await billing_repo.get_reservation_by_job_id(job_id)
        assert resv is not None
        assert resv.amount_reserved == 50
        assert resv.amount_captured == 0
        assert resv.amount_released == 0
        assert resv.status == ReservationStatus.ACTIVE


@pytest.mark.asyncio
async def test_cancel_job_releases_credit_hold(tmp_path: Path):
    """Cancelling an in-flight job must instantly release all held credits back to available balance."""
    app, repo, _, _, credit_service = setup_credit_pipeline_app(tmp_path)
    await repo.init_db()

    # Credit user 50 credits and submit job
    await credit_service.add_purchased_credits(
        user_id=TEST_USER.id,
        payment_id="pay_test_cancel_50",
        amount=50,
        idempotency_key="test_idem_cancel_50",
    )

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/jobs",
            json={"source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "target_clip_count": 3},
        )
        assert res.status_code == 201
        job_id = res.json()["id"]

        # 30 credits held, 20 available
        wallet = await credit_service.get_wallet(TEST_USER.id)
        assert wallet.available_balance == 20
        assert wallet.reserved_balance == 30

        # Cancel job
        cancel_res = client.post(f"/api/v1/jobs/{job_id}/cancel")
        assert cancel_res.status_code == 200

        # Wallet balance should be fully restored to 50
        wallet_restored = await credit_service.get_wallet(TEST_USER.id)
        assert wallet_restored.available_balance == 50
        assert wallet_restored.reserved_balance == 0


@pytest.mark.asyncio
async def test_worker_render_stage_captures_and_releases(tmp_path: Path):
    """Worker render stage captures 10 credits per rendered clip and refunds remaining unrendered clips."""
    _, repo, queue, billing_repo, credit_service = setup_credit_pipeline_app(tmp_path)
    await repo.init_db()

    # 1. User purchases 100 credits
    await credit_service.add_purchased_credits(
        user_id=TEST_USER.id,
        payment_id="pay_worker_test",
        amount=100,
        idempotency_key="test_idem_worker_100",
    )

    # 2. Reserve 30 credits for 3 target clips
    job_id = "job-render-billing-test"
    await credit_service.reserve_credits(
        user_id=TEST_USER.id,
        job_id=job_id,
        target_clip_count=3,
    )

    source_file = tmp_path / "source.mp4"
    source_file.write_bytes(b"dummy video data")

    transcript = TranscriptEntity(
        text="Hello world test",
        language="en",
        duration=1.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=0.0,
                end=1.0,
                text="Hello world",
                words=[
                    WordTiming(word="Hello", start=0.0, end=0.5, probability=0.9),
                    WordTiming(word="world", start=0.6, end=1.0, probability=0.9),
                ],
            )
        ],
    )
    transcript_file = tmp_path / "transcript.json"
    transcript_file.write_text(transcript.model_dump_json(), encoding="utf-8")

    clip_1 = ClipCandidate(
        id="clip-c1",
        job_id=job_id,
        start_time=0.0,
        end_time=1.0,
        title="Clip 1",
        hook="Hook 1",
        virality_score=90,
        rationale="High viral score",
        selected_for_render=True,
    )
    clip_2 = ClipCandidate(
        id="clip-c2",
        job_id=job_id,
        start_time=0.0,
        end_time=1.0,
        title="Clip 2",
        hook="Hook 2",
        virality_score=85,
        rationale="Strong emotional hook",
        selected_for_render=True,
    )

    job = JobEntity(
        id=job_id,
        user_id=TEST_USER.id,
        target_clip_count=3,
        status=JobStatus.RENDERING,
        local_source_path=str(source_file),
        transcript_path=str(transcript_file),
        clip_candidates=[clip_1.model_dump(mode="json"), clip_2.model_dump(mode="json")],
    )
    await repo.create(job)

    # 3. Execute render stage with mock render use case (simulating 2 clips rendered out of 3 requested)
    rendered_output_dir = tmp_path / "rendered"
    rendered_output_dir.mkdir(parents=True, exist_ok=True)
    out_1 = rendered_output_dir / "clip_0.mp4"
    out_1.write_bytes(b"rendered clip 1")
    out_2 = rendered_output_dir / "clip_1.mp4"
    out_2.write_bytes(b"rendered clip 2")

    mock_queue = AsyncMock()
    mock_queue.dequeue_stage_message.return_value = ("msg-rn-1", job_id, 0)

    render_uc = AsyncMock()
    render_uc.execute.side_effect = [
        RenderResult(
            clip_id="clip-c1",
            video_path=out_1,
            thumbnail_path=tmp_path / "thumb1.webp",
            duration=1.0,
            width=1080,
            height=1920,
            render_time_seconds=0.5,
            encoder_used="libx264",
        ),
        RenderResult(
            clip_id="clip-c2",
            video_path=out_2,
            thumbnail_path=tmp_path / "thumb2.webp",
            duration=1.0,
            width=1080,
            height=1920,
            render_time_seconds=0.5,
            encoder_used="libx264",
        ),
    ]

    worker = JobWorker(
        worker_id="render-test-worker",
        queue=mock_queue,
        repository=repo,
        render_use_case=render_uc,
        credit_service=credit_service,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("render")
    assert handled is True

    # 4. Verify billing outcomes:
    # 2 clips captured * 10 = 20 credits consumed
    # 1 unrendered clip * 10 = 10 credits refunded
    # Final available balance = 100 - 20 = 80
    # Final reserved balance = 0
    wallet = await credit_service.get_wallet(TEST_USER.id)
    assert wallet.available_balance == 80
    assert wallet.reserved_balance == 0
    assert wallet.lifetime_consumed == 20

    resv = await billing_repo.get_reservation_by_job_id(job_id)
    assert resv is not None
    assert resv.amount_captured == 20
    assert resv.amount_released == 10
    assert resv.status == ReservationStatus.PARTIALLY_CAPTURED


@pytest.mark.asyncio
async def test_upload_job_insufficient_credits_cleans_file(tmp_path: Path):
    """Uploading a video without credits returns 402 and immediately removes the temp upload."""
    app, _, _, _, _ = setup_credit_pipeline_app(tmp_path)

    file_content = b"fake-video-upload-content" * 100
    with TestClient(app) as client:
        files = {"file": ("recording.mp4", io.BytesIO(file_content), "video/mp4")}
        data = {"target_clip_count": "5"}
        res = client.post("/api/v1/jobs/upload", files=files, data=data)
        assert res.status_code == 402
        assert res.json()["error"]["code"] == "INSUFFICIENT_CREDITS"

        # Verify no orphaned file remains in upload dir
        upload_dir = tmp_path / "uploads"
        if upload_dir.exists():
            remaining_files = list(upload_dir.glob("*.mp4"))
            assert len(remaining_files) == 0
