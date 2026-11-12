"""Unit tests for SqliteJobRepository using an in-memory SQLite database."""

import pytest

from julius.domain.models.job import JobEntity, JobStatus
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository


@pytest.fixture
async def repo():
    # Use SQLite shared in-memory database for testing
    repository = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    await repository.init_db()
    yield repository
    await repository.close()


@pytest.mark.asyncio
async def test_repo_create_and_get(repo: SqliteJobRepository):
    job = JobEntity(
        id="job-repo-01",
        user_id="user-owner-01",
        source_url="https://youtube.com/watch?v=sample123",
        status=JobStatus.QUEUED,
        current_stage="Enqueued in task broker",
    )
    created = await repo.create(job)
    assert created.id == "job-repo-01"
    assert created.user_id == "user-owner-01"

    retrieved = await repo.get_by_id("job-repo-01")
    assert retrieved is not None
    assert retrieved.id == "job-repo-01"
    assert retrieved.user_id == "user-owner-01"
    assert retrieved.source_url == "https://youtube.com/watch?v=sample123"
    assert retrieved.status == JobStatus.QUEUED
    assert retrieved.current_stage == "Enqueued in task broker"
    assert retrieved.created_at.tzinfo is not None


@pytest.mark.asyncio
async def test_repo_get_nonexistent_returns_none(repo: SqliteJobRepository):
    res = await repo.get_by_id("non-existent-id")
    assert res is None


@pytest.mark.asyncio
async def test_repo_update_job(repo: SqliteJobRepository):
    job = JobEntity(id="job-repo-02", user_id="user-owner-01")
    await repo.create(job)

    # Transition and update metadata
    job.transition_to(JobStatus.DOWNLOADING, progress=0.2, stage="Fetching video stream")
    job.media_metadata = {"duration": 120.5, "width": 1920, "height": 1080}
    job.clip_candidates = [{"candidate_id": "c1", "virality_score": 90}]
    job.rendered_clips = [{"clip_id": "r1", "path": "output.mp4"}]
    job.clips = ["r1"]

    updated = await repo.update(job)
    assert updated.status == JobStatus.DOWNLOADING

    # Re-fetch from DB
    reloaded = await repo.get_by_id("job-repo-02")
    assert reloaded is not None
    assert reloaded.user_id == "user-owner-01"
    assert reloaded.status == JobStatus.DOWNLOADING
    assert reloaded.stage_progress == 0.2
    assert reloaded.current_stage == "Fetching video stream"
    assert reloaded.media_metadata == {"duration": 120.5, "width": 1920, "height": 1080}
    assert len(reloaded.clip_candidates) == 1
    assert len(reloaded.rendered_clips) == 1
    assert reloaded.clips == ["r1"]


@pytest.mark.asyncio
async def test_repo_update_nonexistent_raises_key_error(repo: SqliteJobRepository):
    job = JobEntity(id="job-non-existent", user_id="user-owner-01")
    with pytest.raises(KeyError, match="not found in database"):
        await repo.update(job)


@pytest.mark.asyncio
async def test_repo_list_jobs_and_filtering(repo: SqliteJobRepository):
    j1 = JobEntity(id="job-list-1", user_id="user-A", status=JobStatus.QUEUED)
    j2 = JobEntity(id="job-list-2", user_id="user-A", status=JobStatus.DOWNLOADING)
    j3 = JobEntity(id="job-list-3", user_id="user-B", status=JobStatus.COMPLETED)

    await repo.create(j1)
    await repo.create(j2)
    await repo.create(j3)

    all_jobs = await repo.list_jobs(limit=10)
    assert len(all_jobs) == 3

    # Filter by user_id
    user_a_jobs = await repo.list_jobs(user_id="user-A")
    assert len(user_a_jobs) == 2
    assert {j.id for j in user_a_jobs} == {"job-list-1", "job-list-2"}

    user_b_jobs = await repo.list_jobs(user_id="user-B")
    assert len(user_b_jobs) == 1
    assert user_b_jobs[0].id == "job-list-3"

    # Filter by status and user_id
    queued_user_a = await repo.list_jobs(status=JobStatus.QUEUED, user_id="user-A")
    assert len(queued_user_a) == 1
    assert queued_user_a[0].id == "job-list-1"


@pytest.mark.asyncio
async def test_repo_count_and_delete(repo: SqliteJobRepository):
    j1 = JobEntity(id="job-del-1", user_id="user-A", status=JobStatus.FAILED)
    j2 = JobEntity(id="job-del-2", user_id="user-B", status=JobStatus.QUEUED)

    await repo.create(j1)
    await repo.create(j2)

    total_count = await repo.count_jobs()
    assert total_count == 2

    count_user_a = await repo.count_jobs(user_id="user-A")
    assert count_user_a == 1

    failed_count = await repo.count_jobs(status=JobStatus.FAILED)
    assert failed_count == 1

    # Delete
    deleted = await repo.delete("job-del-1")
    assert deleted is True
    assert await repo.count_jobs() == 1
    assert await repo.get_by_id("job-del-1") is None

    # Delete non-existent
    assert await repo.delete("non-existent") is False
