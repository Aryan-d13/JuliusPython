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


@pytest.mark.asyncio
async def test_analyze_transcript_full_priority_cascade(sample_transcript_entity: TranscriptEntity):
    """Verify cascading failover: Gemini fails -> Groq fails -> OpenRouter succeeds."""
    from unittest.mock import patch

    mock_gemini = MagicMock(spec=ISemanticAnalyzer)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.extract_viral_clips = AsyncMock(side_effect=RuntimeError("Gemini quota exhausted"))

    with patch("julius.application.use_cases.analyze_transcript.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            llm_provider="gemini",
            groq_api_key="gsk_test_key",
            groq_model="qwen/qwen3.8-27b",
            openrouter_api_key="sk-or-test-key",
            openrouter_model="baidu/ernie-5.5-flash-preview:free",
            openai_api_key=None,
        )

        with patch("julius.application.use_cases.analyze_transcript.GroqSemanticAdapter") as mock_groq_adapter_cls:
            mock_groq_instance = MagicMock()
            mock_groq_instance.model_name = "qwen/qwen3.8-27b"
            mock_groq_instance.extract_viral_clips = AsyncMock(side_effect=RuntimeError("Groq 429 rate limited"))
            mock_groq_adapter_cls.return_value = mock_groq_instance

            with patch("julius.application.use_cases.analyze_transcript.OpenRouterSemanticAdapter") as mock_or_adapter_cls:
                mock_or_instance = MagicMock()
                mock_or_instance.model_name = "baidu/ernie-5.5-flash-preview:free"
                mock_or_instance.model_used = "baidu/ernie-5.5-flash-preview:free"
                mock_or_instance.extract_viral_clips = AsyncMock(
                    return_value=[
                        ClipCandidate(
                            id="clip-or-cascade",
                            job_id="job-cascade",
                            start_time=0.0,
                            end_time=30.0,
                            duration=30.0,
                            title="OpenRouter Cascade Clip",
                            hook="Testing cascade",
                            summary="OpenRouter handled request after Gemini and Groq",
                            virality_score=92,
                            completeness_score=9,
                            category="tech",
                            language="en",
                            rationale="Cascade verified",
                            tags=["#cascade"],
                        )
                    ]
                )
                mock_or_adapter_cls.return_value = mock_or_instance

                use_case = AnalyzeTranscriptUseCase(analyzer=mock_gemini, provider="gemini")
                result = await use_case.execute(
                    transcript_source=sample_transcript_entity,
                    job_id="job-cascade-001",
                )

                assert result.provider_used == "openrouter-fallback"
                assert result.model_used == "baidu/ernie-5.5-flash-preview:free"
                assert result.total_candidates == 1
                assert result.candidates[0].title == "OpenRouter Cascade Clip"

