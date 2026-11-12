"""Groq Semantic Content Intelligence Adapter.

Implements ISemanticAnalyzer using the official Groq Python SDK (AsyncGroq).
Supports qwen/qwen3.8-27b, structured JSON mode, boundary alignment, and automatic failover.
"""

import json
from uuid import uuid4

import httpx
from groq import AsyncGroq, Groq, APIError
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

PRIMARY_GROQ_MODEL = "qwen/qwen3.8-27b"
FALLBACK_GROQ_MODEL = "openai/gpt-oss-120b"

OPENROUTER_FALLBACK_MODELS = [
    "baidu/ernie-5.5-flash-preview:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-26b-a4b-it:free",
]


class GroqSemanticAdapter(ISemanticAnalyzer):
    """Groq high-speed LPU implementation of ISemanticAnalyzer with OpenRouter fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        openrouter_api_key: str | None = None,
        openrouter_model: str | None = None,
        chunker: TranscriptChunker | None = None,
        ranker: ClipRanker | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.groq_api_key
        self.model_name = model_name or settings.groq_model or PRIMARY_GROQ_MODEL
        self.openrouter_api_key = openrouter_api_key or settings.openrouter_api_key
        self.openrouter_model = openrouter_model or settings.openrouter_model or "baidu/ernie-5.5-flash-preview:free"
        self.chunker = chunker or TranscriptChunker()
        self.ranker = ranker or ClipRanker()

        self._client: AsyncGroq | None = None
        if self.api_key:
            self._client = AsyncGroq(api_key=self.api_key)

    @property
    def client(self) -> AsyncGroq:
        """Lazily verifies and returns the AsyncGroq client."""
        if not self.api_key:
            raise MissingApiKeyError(
                "Groq API key not configured. Set the GROQ_API_KEY environment variable."
            )
        if self._client is None:
            self._client = AsyncGroq(api_key=self.api_key)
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

        # Single-pass full transcript analysis: send the entire transcript in one request
        # so the LLM evaluates the entire video with full global context, eliminates chunk boundaries,
        # avoids repetitive rate limits, and returns true viral highlights in 1 call.
        # Fallback to chunker only for extreme marathon videos (>8000 segments, ~6+ hours).
        raw_candidates = []
        if len(transcript.segments) <= 8000:
            logger.info(
                "Starting Groq semantic transcript analysis (single-pass)",
                job_id=job_id,
                model=self.model_name,
                segments=len(transcript.segments),
                duration=round(transcript.duration, 2),
            )
            system_instruction = VIRAL_ANALYSIS_SYSTEM_PROMPT.format(
                top_n=max_clips,
                min_duration=int(min_duration_seconds),
                max_duration=int(max_duration_seconds),
            )
            user_prompt = format_transcript_for_analysis(
                segments_text_with_timestamps=transcript.formatted_text,
                min_duration=min_duration_seconds,
                max_duration=max_duration_seconds,
                max_clips=max_clips,
                language_hint=transcript.language or "auto",
            )
            response = await self._call_groq_with_retry(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
            )
            raw_candidates.extend(response.clips)
        else:
            chunks = self.chunker.chunk_transcript(transcript)
            logger.info(
                "Starting Groq semantic transcript analysis (chunked fallback for ultra-long media)",
                job_id=job_id,
                model=self.model_name,
                chunks=len(chunks),
                segments=len(transcript.segments),
                duration=round(transcript.duration, 2),
            )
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
        """Executes Groq API invocation with JSON object mode, model fallback, and OpenRouter tertiary fallback."""
        # If Groq API key is missing but OpenRouter is configured, route directly to OpenRouter
        if not self.api_key and self.openrouter_api_key:
            logger.info(
                "Groq API key not set; routing directly to OpenRouter fallback",
                openrouter_model=self.openrouter_model,
            )
            return await self._call_openrouter(system_instruction, user_prompt)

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
                if (
                    "429" in err_msg
                    or "rate limit" in err_msg
                    or "tokens per minute" in err_msg
                    or "model_not_found" in err_msg
                    or "decommissioned" in err_msg
                    or "resource_exhausted" in err_msg
                ):
                    logger.warning(
                        "Groq error encountered on model; trying next fallback",
                        model=model,
                        error=str(exc),
                    )
                    last_error = exc
                    continue
                logger.error("Unhandled Groq API error", model=model, error=str(exc))
                last_error = exc
                break

        # Fallback to OpenRouter if Groq candidate models failed or rate-limited
        if self.openrouter_api_key:
            try:
                logger.warning(
                    "Groq models failed or rate-limited; attempting OpenRouter fallback",
                    openrouter_model=self.openrouter_model,
                    groq_error=str(last_error),
                )
                return await self._call_openrouter(
                    system_instruction=system_instruction,
                    user_prompt=user_prompt,
                )
            except Exception as or_exc:
                logger.error(
                    "OpenRouter fallback failed after Groq errors",
                    openrouter_model=self.openrouter_model,
                    error=str(or_exc),
                )
                if last_error is None:
                    last_error = or_exc

        if isinstance(last_error, json.JSONDecodeError):
            raise InvalidLlmResponseError(f"Groq output could not be parsed as JSON: {last_error}")
        raise RateLimitError(f"Groq and OpenRouter requests failed across candidate models: {last_error}")

    async def _call_openrouter(
        self,
        system_instruction: str,
        user_prompt: str,
    ) -> LLMSemanticAnalysisResponse:
        """Executes completion via OpenRouter API with JSON mode and fallback through candidate models."""
        if not self.openrouter_api_key:
            raise MissingApiKeyError("OpenRouter API key not configured")

        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://julius.ai",
            "X-Title": "Julius AI Video Automation",
        }

        models_to_try = [self.openrouter_model]
        for m in OPENROUTER_FALLBACK_MODELS:
            if m not in models_to_try:
                models_to_try.append(m)

        last_error = None
        for model in models_to_try:
            payload = {
                "model": model,
                "messages": [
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
                "response_format": {"type": "json_object"},
                "temperature": 0.3,
            }

            logger.debug("Dispatching completion to OpenRouter", model=model)
            async with httpx.AsyncClient(timeout=60.0) as client:
                try:
                    res = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                except Exception as net_err:
                    logger.warning("OpenRouter network error on model; trying next", model=model, error=str(net_err))
                    last_error = net_err
                    continue

                if res.status_code != 200:
                    logger.warning(
                        "OpenRouter API request failed; trying next fallback model",
                        model=model,
                        status_code=res.status_code,
                        response=res.text[:200],
                    )
                    last_error = SemanticAnalysisError(f"OpenRouter ({model}) failed ({res.status_code}): {res.text}")
                    continue

                body = res.json()
                choices = body.get("choices", [])
                if not choices:
                    last_error = InvalidLlmResponseError(f"OpenRouter {model} returned no choices")
                    continue

                content = choices[0].get("message", {}).get("content", "")
                if not content:
                    last_error = InvalidLlmResponseError(f"OpenRouter {model} returned empty content")
                    continue

                clean_content = content.strip()
                if clean_content.startswith("```json"):
                    clean_content = clean_content[7:]
                if clean_content.startswith("```"):
                    clean_content = clean_content[3:]
                if clean_content.endswith("```"):
                    clean_content = clean_content[:-3]
                clean_content = clean_content.strip()

                try:
                    data = json.loads(clean_content)
                    self.model_used = model
                    return LLMSemanticAnalysisResponse.model_validate(data)
                except Exception as parse_err:
                    logger.warning("Failed to parse OpenRouter response; trying next", model=model, error=str(parse_err))
                    last_error = parse_err
                    continue

        if last_error:
            raise last_error
        raise SemanticAnalysisError(f"All OpenRouter fallback models failed: {models_to_try}")
