"""Groq Semantic Content Intelligence Adapter.

Implements ISemanticAnalyzer using Groq's high-speed inference engine via OpenAI-compatible API.
Supports Meta Llama 3.3 70B Versatile, Llama 3.1 8B Instant, structured JSON mode,
boundary alignment, and automatic failover.
"""

import json
from uuid import uuid4

import openai
from openai import AsyncOpenAI
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from julius.config.settings import get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.analyzer import ISemanticAnalyzer
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.llm.boundary_aligner import ClipBoundaryAligner
from julius.infrastructure.llm.chunker import TranscriptChunker
from julius.infrastructure.llm.exceptions import (
    EmptyTranscriptError,
    InvalidLlmResponseError,
    MissingApiKeyError,
    RateLimitError,
    SemanticAnalysisError,
)
from julius.infrastructure.llm.prompts import (
    VIRAL_ANALYSIS_SYSTEM_PROMPT,
    format_transcript_for_analysis,
)
from julius.infrastructure.llm.ranker import ClipRanker
from julius.infrastructure.llm.schemas import LLMSemanticAnalysisResponse

logger = get_logger("julius.llm.groq")

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
PRIMARY_GROQ_MODEL = "llama-3.3-70b-versatile"
FALLBACK_GROQ_MODEL = "llama-3.1-8b-instant"


class GroqSemanticAdapter(ISemanticAnalyzer):
    """Groq high-speed LPU implementation of ISemanticAnalyzer."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        base_url: str = GROQ_BASE_URL,
        chunker: TranscriptChunker | None = None,
        ranker: ClipRanker | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.groq_api_key
        self.model_name = model_name or settings.groq_model or PRIMARY_GROQ_MODEL
        self.base_url = base_url
        self.chunker = chunker or TranscriptChunker()
        self.ranker = ranker or ClipRanker()

        self._client: AsyncOpenAI | None = None
        if self.api_key:
            self._client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)

    @property
    def client(self) -> AsyncOpenAI:
        """Lazily verifies and returns the AsyncOpenAI client configured for Groq."""
        if not self.api_key:
            raise MissingApiKeyError(
                "Groq API key not configured. Set the GROQ_API_KEY environment variable."
            )
        if self._client is None:
            self._client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    async def extract_viral_clips(
        self,
        job_id: str,
        transcript: TranscriptEntity,
        max_clips: int = 5,
        min_duration_seconds: float = 30.0,
        max_duration_seconds: float = 60.0,
    ) -> list[ClipCandidate]:
        """Analyzes a transcript via Groq to identify high-retention short-form video clip candidates."""
        if not transcript.segments:
            raise EmptyTranscriptError(
                f"Cannot extract clips from empty transcript (job_id={job_id})"
            )

        if transcript.duration < min_duration_seconds:
            words = transcript.words
            if not words or len(words) < 5:
                logger.warning(
                    "Transcript duration is shorter than target minimum clip duration with insufficient words",
                    duration=transcript.duration,
                    min_duration=min_duration_seconds,
                    words_count=len(words) if words else 0,
                )
                return []

        # 1. Chunk transcript if it exceeds context limit
        chunks = self.chunker.chunk_transcript(transcript)
        logger.info(
            "Starting Groq semantic transcript analysis",
            job_id=job_id,
            model=self.model_name,
            chunks=len(chunks),
            segments=len(transcript.segments),
            duration=round(transcript.duration, 2),
        )

        raw_candidates = []
        for i, chunk in enumerate(chunks):
            logger.debug(
                "Processing transcript chunk with Groq",
                chunk_index=i + 1,
                total_chunks=len(chunks),
                chunk_segments=len(chunk.segments),
            )

            system_instruction = VIRAL_ANALYSIS_SYSTEM_PROMPT.format(
                top_n=max_clips,
                min_duration=int(min_duration_seconds),
                max_duration=int(max_duration_seconds),
            )
            user_prompt = format_transcript_for_analysis(
                segments_text_with_timestamps=chunk.formatted_text,
                min_duration=min_duration_seconds,
                max_duration=max_duration_seconds,
                max_clips=max_clips,
                language_hint=transcript.language or "auto",
            )

            chunk_response = await self._call_groq_with_retry(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
            )
            raw_candidates.extend(chunk_response.clips)

        # 2. Align timestamps to authoritative transcript word/sentence boundaries
        aligner = ClipBoundaryAligner(transcript=transcript)
        aligned_candidates: list[ClipCandidate] = []

        for raw in raw_candidates:
            aligned_start, aligned_end = aligner.align_boundaries(
                target_start=raw.start_time,
                target_end=raw.end_time,
                min_duration=min_duration_seconds,
                max_duration=max_duration_seconds,
            )
            duration = round(aligned_end - aligned_start, 3)

            if duration < 5.0:
                continue

            clip_id = f"clip-{uuid4().hex[:8]}"
            candidate = ClipCandidate(
                id=clip_id,
                job_id=job_id,
                start_time=aligned_start,
                end_time=aligned_end,
                duration=duration,
                title=raw.title.strip(),
                hook=raw.hook.strip(),
                pov_en=getattr(raw, "pov_en", "").strip(),
                pov_hi=getattr(raw, "pov_hi", "").strip(),
                summary=raw.summary.strip(),
                virality_score=raw.virality_score,
                completeness_score=raw.completeness_score,
                category=raw.category.strip().lower(),
                language=raw.language or transcript.language,
                rationale=raw.rationale.strip(),
                tags=raw.tags or ["#shorts", "#viral"],
                selected_for_render=True,
            )
            aligned_candidates.append(candidate)

        # 3. Deduplicate overlapping selections and rank by composite virality score
        final_clips = self.ranker.rank_and_deduplicate(aligned_candidates, max_clips=max_clips)

        logger.info(
            "Groq semantic analysis complete",
            job_id=job_id,
            discovered_candidates=len(raw_candidates),
            final_clips_selected=len(final_clips),
        )
        return final_clips

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1.2, min=1, max=6),
        retry=retry_if_exception_type((RateLimitError, TimeoutError)),
        reraise=True,
    )
    async def _call_groq_with_retry(
        self,
        system_instruction: str,
        user_prompt: str,
    ) -> LLMSemanticAnalysisResponse:
        """Executes Groq API invocation with JSON object mode and automatic model fallback."""
        models_to_try = [self.model_name]
        if self.model_name != FALLBACK_GROQ_MODEL:
            models_to_try.append(FALLBACK_GROQ_MODEL)

        last_error = None
        for model in models_to_try:
            try:
                logger.debug("Dispatching completion to Groq", model=model)
                completion = await self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                system_instruction
                                + "\n\nCRITICAL: Output ONLY a valid JSON object matching the requested schema. "
                                "Do NOT include markdown backticks or commentary."
                            ),
                        },
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.3,
                )

                content = completion.choices[0].message.content
                if not content:
                    raise InvalidLlmResponseError(f"Groq model {model} returned empty response")

                # Clean potential markdown wrapping if present
                clean_content = content.strip()
                if clean_content.startswith("```json"):
                    clean_content = clean_content[7:]
                if clean_content.startswith("```"):
                    clean_content = clean_content[3:]
                if clean_content.endswith("```"):
                    clean_content = clean_content[:-3]
                clean_content = clean_content.strip()

                data = json.loads(clean_content)
                return LLMSemanticAnalysisResponse.model_validate(data)

            except json.JSONDecodeError as json_err:
                logger.warning(
                    "Groq response JSON decode failure; trying next model if available",
                    model=model,
                    error=str(json_err),
                )
                last_error = json_err
                continue

            except Exception as exc:
                err_msg = str(exc).lower()
                if "429" in err_msg or "rate limit" in err_msg or "tokens per minute" in err_msg:
                    logger.warning(
                        "Groq rate limit encountered on model; trying fallback model",
                        model=model,
                        error=str(exc),
                    )
                    last_error = exc
                    continue
                logger.error("Unhandled Groq API error", model=model, error=str(exc))
                raise SemanticAnalysisError(f"Groq API request failed: {exc}") from exc

        if isinstance(last_error, json.JSONDecodeError):
            raise InvalidLlmResponseError(f"Groq output could not be parsed as JSON: {last_error}")
        raise RateLimitError(f"Groq request failed across candidate models: {last_error}")

