"""OpenAI Semantic Content Intelligence Adapter.

Implements ISemanticAnalyzer using the official OpenAI SDK.
Extracts high-retention short-form video clip candidates using structured outputs,
temporal boundary alignment, and exponential backoff retry handling.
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

logger = get_logger("julius.llm.openai")


class OpenAISemanticAdapter(ISemanticAnalyzer):
    """OpenAI implementation of ISemanticAnalyzer supporting GPT-4o, GPT-4o-mini, and compatible APIs."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        base_url: str | None = None,
        chunker: TranscriptChunker | None = None,
        ranker: ClipRanker | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.openai_api_key
        self.model_name = model_name or settings.openai_model
        self.base_url = base_url
        self.chunker = chunker or TranscriptChunker()
        self.ranker = ranker or ClipRanker()

        self._client: AsyncOpenAI | None = None
        if self.api_key:
            self._client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)

    @property
    def client(self) -> AsyncOpenAI:
        """Lazily verifies and returns the AsyncOpenAI client."""
        if not self.api_key:
            raise MissingApiKeyError(
                "OpenAI API key not configured. Set the OPENAI_API_KEY environment variable."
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
        """Analyzes a transcript to identify high-retention short-form video clip candidates."""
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

            logger.info(
                "Transcript duration is shorter than target minimum clip duration; packaging full excerpt as clip",
                duration=transcript.duration,
                min_duration=min_duration_seconds,
            )
            start = 0.0
            end = transcript.duration
            hook = " ".join(w.word for w in words[:10])
            return [
                ClipCandidate(
                    id=f"clip-{uuid4().hex[:8]}",
                    job_id=job_id,
                    start_time=start,
                    end_time=end,
                    duration=round(end - start, 2),
                    title="Key Highlight",
                    hook=hook or "Highlight",
                    virality_score=85,
                    rationale="Video duration is shorter than standard clip threshold; full media packaged as primary vertical short.",
                    summary=transcript.full_text[:200],
                    category="education",
                    language=transcript.language or "en",
                )
            ]

        logger.info(
            "Starting OpenAI semantic transcript analysis",
            job_id=job_id,
            model=self.model_name,
            duration=transcript.duration,
            segments=len(transcript.segments),
            language=transcript.language,
        )

        # Single-pass full transcript analysis: send entire transcript in one request
        # Fallback to chunker only for extreme marathon media (>8000 segments, ~6+ hours).
        raw_candidates = []
        system_instruction = VIRAL_ANALYSIS_SYSTEM_PROMPT.format(
            min_duration=min_duration_seconds,
            max_duration=max_duration_seconds,
            top_n=max_clips,
            max_clips=max_clips,
        )

        if len(transcript.segments) <= 8000:
            user_prompt = format_transcript_for_analysis(
                segments_text_with_timestamps=transcript.formatted_text,
                min_duration=min_duration_seconds,
                max_duration=max_duration_seconds,
                max_clips=max_clips,
                language_hint=transcript.language,
            )
            response = await self._call_openai_with_retry(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
            )
            raw_candidates.extend(response.clips)
        else:
            chunks = self.chunker.chunk_transcript(transcript)
            for chunk in chunks:
                user_prompt = format_transcript_for_analysis(
                    segments_text_with_timestamps=chunk.formatted_text,
                    min_duration=min_duration_seconds,
                    max_duration=max_duration_seconds,
                    max_clips=max_clips,
                    language_hint=transcript.language,
                )
                chunk_response = await self._call_openai_with_retry(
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
            "OpenAI semantic analysis complete",
            job_id=job_id,
            discovered_candidates=len(raw_candidates),
            final_clips_selected=len(final_clips),
        )
        return final_clips

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1.5, min=2, max=10),
        retry=retry_if_exception_type((RateLimitError, TimeoutError)),
        reraise=True,
    )
    async def _call_openai_with_retry(
        self,
        system_instruction: str,
        user_prompt: str,
    ) -> LLMSemanticAnalysisResponse:
        """Executes OpenAI API invocation with structured JSON parsing and backoff retry."""
        try:
            # First attempt structured parse API
            try:
                completion = await self.client.beta.chat.completions.parse(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format=LLMSemanticAnalysisResponse,
                    temperature=0.3,
                )
                if completion.choices and completion.choices[0].message.parsed:
                    return completion.choices[0].message.parsed
            except (
                AttributeError,
                TypeError,
                ValueError,
                RuntimeError,
                openai.APIError,
            ) as parse_err:
                logger.debug(
                    "OpenAI structured parse unsupported or failed; falling back to standard json_object mode",
                    error=str(parse_err),
                )

            # Fallback to standard json_object mode
            completion = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": system_instruction
                        + "\nYou must emit valid JSON matching the schema.",
                    },
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
            )

            content = completion.choices[0].message.content
            if not content:
                raise InvalidLlmResponseError("OpenAI returned empty response content")

            data = json.loads(content)
            return LLMSemanticAnalysisResponse.model_validate(data)

        except (RateLimitError, TimeoutError):
            raise
        except MissingApiKeyError:
            raise
        except json.JSONDecodeError as exc:
            logger.error("Failed to decode JSON from OpenAI response", error=str(exc))
            raise InvalidLlmResponseError(
                f"OpenAI output could not be parsed as JSON: {exc}"
            ) from exc
        except Exception as exc:
            err_msg = str(exc).lower()
            if "429" in err_msg or "rate limit" in err_msg or "quota" in err_msg:
                logger.warning(
                    "OpenAI rate limit encountered; initiating exponential backoff retry",
                    error=str(exc),
                )
                raise RateLimitError(f"OpenAI rate limit exceeded: {exc}") from exc
            logger.error("Unhandled OpenAI API error", error=str(exc))
            raise SemanticAnalysisError(f"OpenAI API request failed: {exc}") from exc
