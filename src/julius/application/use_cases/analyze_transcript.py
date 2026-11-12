"""Use Case: Analyze Transcript for Viral Short-Form Clips.

Coordinates semantic analysis across LLM providers, performs structured extraction,
applies timestamp boundary alignment, and produces ranked ClipCandidate domain models.
"""

import json
import time
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from julius.config.settings import get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.analyzer import ISemanticAnalyzer
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.llm.gemini_adapter import GeminiSemanticAdapter
from julius.infrastructure.llm.groq_adapter import GroqSemanticAdapter
from julius.infrastructure.llm.heuristic_adapter import HeuristicSemanticAdapter
from julius.infrastructure.llm.openai_adapter import OpenAISemanticAdapter
from julius.infrastructure.llm.openrouter_adapter import OpenRouterSemanticAdapter

logger = get_logger("julius.use_case.analyze")


class AnalysisResult(BaseModel):
    """Aggregate result from semantic content intelligence analysis."""

    job_id: str = Field(..., description="Unique job execution identifier")
    candidates: list[ClipCandidate] = Field(
        default_factory=list, description="Ranked list of short-form video clip candidates"
    )
    total_candidates: int = Field(..., ge=0, description="Number of candidates extracted")
    provider_used: str = Field(..., description="LLM provider utilized (e.g. gemini, openai)")
    model_used: str = Field(..., description="LLM model identifier")
    execution_time_seconds: float = Field(
        ..., ge=0.0, description="Total analysis latency in seconds"
    )


class AnalyzeTranscriptUseCase:
    """Coordinates transcript loading, LLM provider selection, and clip discovery."""

    def __init__(
        self,
        analyzer: ISemanticAnalyzer | None = None,
        provider: str | None = None,
    ):
        settings = get_settings()
        self.target_provider = provider or settings.llm_provider

        if analyzer is not None:
            self.analyzer = analyzer
        elif self.target_provider.lower() == "heuristic":
            self.analyzer = HeuristicSemanticAdapter()
        elif self.target_provider.lower() == "groq":
            self.analyzer = GroqSemanticAdapter(
                api_key=settings.groq_api_key,
                model_name=settings.groq_model,
                openrouter_api_key=settings.openrouter_api_key,
                openrouter_model=settings.openrouter_model,
            )
        elif self.target_provider.lower() == "openrouter":
            self.analyzer = OpenRouterSemanticAdapter(
                api_key=settings.openrouter_api_key,
                model_name=settings.openrouter_model,
            )
        elif self.target_provider.lower() == "openai":
            self.analyzer = OpenAISemanticAdapter(
                api_key=settings.openai_api_key,
                model_name=settings.openai_model,
            )
        else:
            self.analyzer = GeminiSemanticAdapter(
                api_key=settings.gemini_api_key,
                model_name=settings.gemini_model,
            )

    async def execute(
        self,
        transcript_source: TranscriptEntity | Path | str,
        job_id: str | None = None,
        max_clips: int = 5,
        min_duration_seconds: float = 30.0,
        max_duration_seconds: float = 60.0,
    ) -> AnalysisResult:
        """Executes semantic analysis on a transcript.

        Args:
            transcript_source: In-memory TranscriptEntity or file path to transcript JSON.
            job_id: Optional custom job identifier.
            max_clips: Maximum number of clip candidates to extract.
            min_duration_seconds: Minimum clip duration constraint.
            max_duration_seconds: Maximum clip duration constraint.

        Returns:
            AnalysisResult containing ranked ClipCandidate objects and telemetry.
        """
        active_job_id = job_id or f"job-{uuid4().hex[:12]}"
        transcript = self._resolve_transcript(transcript_source)

        # Zero-speech / empty transcript handling
        if not transcript.words and not transcript.segments:
            logger.warning(
                "Transcript contains zero speech words or segments; skipping LLM analysis",
                job_id=active_job_id,
            )
            return AnalysisResult(
                job_id=active_job_id,
                candidates=[],
                total_candidates=0,
                provider_used=self.target_provider,
                model_used="none",
                execution_time_seconds=0.0,
            )

        logger.info(
            "Executing semantic analysis use case",
            job_id=active_job_id,
            provider=self.target_provider,
            max_clips=max_clips,
            target_duration=f"{min_duration_seconds:.0f}s - {max_duration_seconds:.0f}s",
            transcript_duration=f"{transcript.duration:.2f}s",
            segments=len(transcript.segments),
        )

        start_time = time.perf_counter()

        try:
            candidates = await self.analyzer.extract_viral_clips(
                job_id=active_job_id,
                transcript=transcript,
                max_clips=max_clips,
                min_duration_seconds=min_duration_seconds,
                max_duration_seconds=max_duration_seconds,
            )
            provider_used = self.target_provider
            model_name = getattr(self.analyzer, "model_used", getattr(self.analyzer, "model_name", "unknown"))
            if not candidates:
                raise ValueError("Semantic analyzer returned 0 candidates")
        except Exception as exc:
            settings = get_settings()
            candidates = None

            # Fallback 1: If primary failed and Groq is configured, try Groq high-speed LPU
            if self.target_provider.lower() != "groq" and settings.groq_api_key:
                logger.warning(
                    f"{self.target_provider} analysis failed; falling back to Groq secondary provider",
                    job_id=active_job_id,
                    primary_error=str(exc),
                )
                try:
                    groq_adapter = GroqSemanticAdapter(
                        api_key=settings.groq_api_key,
                        model_name=settings.groq_model,
                    )
                    candidates = await groq_adapter.extract_viral_clips(
                        job_id=active_job_id,
                        transcript=transcript,
                        max_clips=max_clips,
                        min_duration_seconds=min_duration_seconds,
                        max_duration_seconds=max_duration_seconds,
                    )
                    provider_used = "groq-fallback"
                    model_name = getattr(groq_adapter, "model_used", groq_adapter.model_name)
                except Exception as groq_exc:
                    logger.warning(
                        "Groq fallback analysis also failed; proceeding to next fallback",
                        job_id=active_job_id,
                        groq_error=str(groq_exc),
                    )

            # Fallback 2: If previous failed and OpenRouter is configured, try OpenRouter
            if candidates is None and self.target_provider.lower() != "openrouter" and settings.openrouter_api_key:
                logger.warning(
                    "Cloud LLM analysis failed; falling back to OpenRouter provider",
                    job_id=active_job_id,
                    prior_error=str(exc),
                )
                try:
                    openrouter_adapter = OpenRouterSemanticAdapter(
                        api_key=settings.openrouter_api_key,
                        model_name=settings.openrouter_model,
                    )
                    candidates = await openrouter_adapter.extract_viral_clips(
                        job_id=active_job_id,
                        transcript=transcript,
                        max_clips=max_clips,
                        min_duration_seconds=min_duration_seconds,
                        max_duration_seconds=max_duration_seconds,
                    )
                    provider_used = "openrouter-fallback"
                    model_name = getattr(openrouter_adapter, "model_used", openrouter_adapter.model_name)
                except Exception as or_exc:
                    logger.warning(
                        "OpenRouter fallback analysis also failed; proceeding to next fallback",
                        job_id=active_job_id,
                        openrouter_error=str(or_exc),
                    )

            # Fallback 2: If previous failed and OpenAI is configured, try OpenAI
            if candidates is None and self.target_provider.lower() != "openai" and settings.openai_api_key:
                logger.warning(
                    "Cloud LLM analysis failed; falling back to OpenAI tertiary provider",
                    job_id=active_job_id,
                    prior_error=str(exc),
                )
                try:
                    openai_adapter = OpenAISemanticAdapter(
                        api_key=settings.openai_api_key,
                        model_name=settings.openai_model,
                    )
                    candidates = await openai_adapter.extract_viral_clips(
                        job_id=active_job_id,
                        transcript=transcript,
                        max_clips=max_clips,
                        min_duration_seconds=min_duration_seconds,
                        max_duration_seconds=max_duration_seconds,
                    )
                    provider_used = "openai-fallback"
                    model_name = openai_adapter.model_name
                except Exception as openai_exc:
                    logger.warning(
                        "OpenAI fallback analysis also failed; proceeding to offline heuristic",
                        job_id=active_job_id,
                        openai_error=str(openai_exc),
                    )

            # Fallback 3: Offline speech density heuristics
            if candidates is None:
                if not isinstance(self.analyzer, HeuristicSemanticAdapter):
                    logger.warning(
                        "Cloud LLM analysis unavailable or failed; falling back to offline speech density heuristics",
                        job_id=active_job_id,
                        error=str(exc),
                    )
                    heuristic = HeuristicSemanticAdapter()
                    candidates = await heuristic.extract_viral_clips(
                        job_id=active_job_id,
                        transcript=transcript,
                        max_clips=max_clips,
                        min_duration_seconds=min_duration_seconds,
                        max_duration_seconds=max_duration_seconds,
                    )
                    provider_used = "heuristic-fallback"
                    model_name = heuristic.model_name
                else:
                    raise

        elapsed = time.perf_counter() - start_time

        logger.info(
            "Semantic analysis use case completed",
            job_id=active_job_id,
            candidates_extracted=len(candidates),
            elapsed_seconds=round(elapsed, 2),
        )

        return AnalysisResult(
            job_id=active_job_id,
            candidates=candidates,
            total_candidates=len(candidates),
            provider_used=provider_used,
            model_used=model_name,
            execution_time_seconds=round(elapsed, 2),
        )

    def _resolve_transcript(
        self, transcript_source: TranscriptEntity | Path | str
    ) -> TranscriptEntity:
        """Parses transcript from file path or validates existing domain entity."""
        if isinstance(transcript_source, TranscriptEntity):
            return transcript_source

        path = Path(transcript_source).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Transcript JSON file not found: {path}")

        try:
            content = path.read_text(encoding="utf-8")
            data = json.loads(content)
            return TranscriptEntity.model_validate(data)
        except Exception as exc:
            raise ValueError(f"Failed to parse valid TranscriptEntity from {path}: {exc}") from exc
