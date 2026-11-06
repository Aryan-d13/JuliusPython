"""Unit tests for AnalyzeTranscriptUseCase."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from julius.application.use_cases.analyze_transcript import (
    AnalysisResult,
    AnalyzeTranscriptUseCase,
)
from julius.domain.interfaces.analyzer import ISemanticAnalyzer
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming


@pytest.fixture
def sample_transcript_entity() -> TranscriptEntity:
    return TranscriptEntity(
        language="en",
        duration=65.0,
        segments=[
            TranscriptSegment(
                id=0,
                start=0.0,
                end=35.0,
                text="Autonomous AI workflows are replacing manual video editing pipelines completely.",
                words=[WordTiming(word="Autonomous", start=0.0, end=1.0)],
            ),
            TranscriptSegment(
                id=1,
                start=35.5,
                end=64.0,
                text="The speed and precision of neural speech alignment make it unmatched.",
                words=[WordTiming(word="unmatched.", start=63.0, end=64.0)],
            ),
        ],
    )


@pytest.fixture
def mock_analyzer() -> ISemanticAnalyzer:
    analyzer = MagicMock(spec=ISemanticAnalyzer)
    analyzer.model_name = "mock-model-v1"
    analyzer.extract_viral_clips = AsyncMock(
        return_value=[
            ClipCandidate(
                id="clip-mock-01",
                job_id="job-101",
                start_time=0.0,
                end_time=35.0,
                duration=35.0,
                title="The Death of Manual Video Editing",
                hook="Autonomous AI workflows are replacing manual video editing pipelines.",
                summary="Discusses autonomous video production advancements.",
                virality_score=94,
                completeness_score=9,
                category="insight",
                language="en",
                rationale="Compelling industry prediction hook.",
                tags=["#ai", "#video", "#automation"],
            )
        ]
    )
    return analyzer


@pytest.mark.asyncio
async def test_use_case_with_transcript_entity(
    sample_transcript_entity: TranscriptEntity, mock_analyzer: ISemanticAnalyzer
):
    use_case = AnalyzeTranscriptUseCase(analyzer=mock_analyzer, provider="mock")
    result = await use_case.execute(
        transcript_source=sample_transcript_entity,
        job_id="job-test-001",
        max_clips=3,
    )

    assert isinstance(result, AnalysisResult)
    assert result.job_id == "job-test-001"
    assert result.total_candidates == 1
    assert result.candidates[0].title == "The Death of Manual Video Editing"
    assert result.execution_time_seconds >= 0.0
    assert result.model_used == "mock-model-v1"


@pytest.mark.asyncio
async def test_use_case_with_transcript_json_file(
    sample_transcript_entity: TranscriptEntity,
    mock_analyzer: ISemanticAnalyzer,
    tmp_path: Path,
):
    json_path = tmp_path / "sample.transcript.json"
    json_path.write_text(sample_transcript_entity.model_dump_json(indent=2), encoding="utf-8")

    use_case = AnalyzeTranscriptUseCase(analyzer=mock_analyzer, provider="mock")
    result = await use_case.execute(
        transcript_source=json_path,
        job_id="job-file-002",
    )

    assert result.total_candidates == 1
    assert result.candidates[0].id == "clip-mock-01"


@pytest.mark.asyncio
async def test_use_case_missing_transcript_file_raises_error(mock_analyzer: ISemanticAnalyzer):
    use_case = AnalyzeTranscriptUseCase(analyzer=mock_analyzer)
    with pytest.raises(FileNotFoundError, match="Transcript JSON file not found"):
        await use_case.execute(transcript_source=Path("non_existent_transcript.json"))


@pytest.mark.asyncio
async def test_use_case_corrupted_json_file_raises_error(
    mock_analyzer: ISemanticAnalyzer, tmp_path: Path
):
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("NOT_VALID_JSON", encoding="utf-8")

    use_case = AnalyzeTranscriptUseCase(analyzer=mock_analyzer)
    with pytest.raises(ValueError, match="Failed to parse valid TranscriptEntity"):
        await use_case.execute(transcript_source=corrupt_path)
