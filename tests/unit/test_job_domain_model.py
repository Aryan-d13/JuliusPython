from julius.domain.models.job import JobEntity, JobStatus


def test_job_pending_initial_state():
    job = JobEntity(id="job-test-1", user_id="user-test-1", source_url="https://youtu.be/dummy")
    assert job.status == JobStatus.PENDING
    assert job.current_stage == "Waiting for available worker..."
    assert not job.status.is_terminal


def test_job_pending_to_downloading_transition():
    job = JobEntity(id="job-test-2", user_id="user-test-2", source_url="https://youtu.be/dummy")
    job.transition_to(JobStatus.DOWNLOADING, stage="Downloading source media")
    assert job.status == JobStatus.DOWNLOADING


def test_job_queued_alias_compatibility():
    assert JobStatus.QUEUED == JobStatus.PENDING
