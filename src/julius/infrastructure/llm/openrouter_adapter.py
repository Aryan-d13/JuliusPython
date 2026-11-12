"""OpenRouter Semantic Content Intelligence Adapter.

Implements ISemanticAnalyzer using OpenRouter's OpenAI-compatible completions API.
Supports baidu/ernie-5.5-flash-preview:free, Qwen, DeepSeek, and other OpenRouter models,
with structured JSON response parsing, word-level boundary alignment, and attribution headers.
"""

import json
from uuid import uuid4

import httpx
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

logger = get_logger("julius.llm.openrouter")

DEFAULT_OPENROUTER_MODEL = "baidu/ernie-5.5-flash-preview:free"
DEFAULT_OPENROUTER_MODELS = [
    "baidu/ernie-5.5-flash-preview:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-26b-a4b-it:free",
]
OPENROUTER_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterSemanticAdapter(ISemanticAnalyzer):
    """OpenRouter implementation of ISemanticAnalyzer supporting candidate model priority failover."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        models: list[str] | None = None,
        chunker: TranscriptChunker | None = None,
        ranker: ClipRanker | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.openrouter_api_key
        self.model_name = model_name or settings.openrouter_model or DEFAULT_OPENROUTER_MODEL
        self.models = list(models) if models else [self.model_name]
        for m in DEFAULT_OPENROUTER_MODELS:
            if m not in self.models:
                self.models.append(m)
        self.model_used = self.model_name
        self.chunker = chunker or TranscriptChunker()
        self.ranker = ranker or ClipRanker()

    async def extract_viral_clips(
        self,
        job_id: str,
        transcript: TranscriptEntity,
        max_clips: int = 5,
        min_duration_seconds: float = 30.0,
        max_duration_seconds: float = 60.0,
    ) -> list[ClipCandidate]:
        """Analyzes transcript segments via OpenRouter to select viral candidate moments."""
        if not transcript.segments:
            raise EmptyTranscriptError(
                f"Cannot extract clips from empty transcript (job_id={job_id})"
            )

        if transcript.duration < min_duration_seconds:
            words = transcript.words
            if not words or len(words) < 5:
                logger.warning(
                    "Transcript duration is shorter than target minimum clip duration",
                    duration=transcript.duration,
                    min_duration=min_duration_seconds,
                    words_count=len(words) if words else 0,
                )
                return []

        # Single-pass full transcript analysis: send the entire transcript in one request
        # so OpenRouter evaluates the full context, avoids chunk seams, and selects global top clips.
        # Fallback to chunker only for extreme marathon media (>8000 segments, ~6+ hours).
        raw_candidates = []
        if len(transcript.segments) <= 8000:
            logger.info(
                "Starting OpenRouter semantic transcript analysis (single-pass)",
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
            response = await self._call_openrouter_with_retry(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
            )
            raw_candidates.extend(response.clips)
        else:
            chunks = self.chunker.chunk_transcript(transcript)
            logger.info(
                "Starting OpenRouter semantic transcript analysis (chunked fallback for ultra-long media)",
                job_id=job_id,
                model=self.model_name,
                chunks=len(chunks),
                segments=len(transcript.segments),
                duration=round(transcript.duration, 2),
            )
            for i, chunk in enumerate(chunks):
                logger.debug(
                    "Processing transcript chunk with OpenRouter",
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
                chunk_response = await self._call_openrouter_with_retry(
                    system_instruction=system_instruction,
                    user_prompt=user_prompt,
                )
                raw_candidates.extend(chunk_response.clips)

        # Align boundaries to word timestamps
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

            candidate = ClipCandidate(
                id=f"clip-{uuid4().hex[:8]}",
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

        final_clips = self.ranker.rank_and_deduplicate(aligned_candidates, max_clips=max_clips)
        logger.info(
            "OpenRouter semantic analysis complete",
            job_id=job_id,
            discovered_candidates=len(raw_candidates),
            final_clips_selected=len(final_clips),
        )
        return final_clips

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1.2, min=1, max=6),
        retry=retry_if_exception_type((RateLimitError, TimeoutError, httpx.RequestError)),
        reraise=True,
    )
    async def _call_openrouter_with_retry(
        self,
        system_instruction: str,
        user_prompt: str,
    ) -> LLMSemanticAnalysisResponse:
        """Invokes OpenRouter API endpoint with JSON mode and fallback across candidate models."""
        if not self.api_key:
            raise MissingApiKeyError(
                "OpenRouter API key not configured. Set OPENROUTER_API_KEY environment variable."
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://julius.ai",
            "X-Title": "Julius AI Video Automation",
        }

        last_error = None
        for model in self.models:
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

            logger.debug("Dispatching request to OpenRouter", model=model)
            async with httpx.AsyncClient(timeout=60.0) as client:
                try:
                    res = await client.post(
                        OPENROUTER_ENDPOINT,
                        headers=headers,
                        json=payload,
                    )
                except (httpx.TimeoutException, TimeoutError) as exc:
                    logger.warning("OpenRouter model timed out; trying next fallback", model=model, error=str(exc))
                    last_error = TimeoutError(f"OpenRouter model {model} timed out: {exc}")
                    continue
                except httpx.RequestError as exc:
                    logger.warning("OpenRouter network error on model; trying next fallback", model=model, error=str(exc))
                    last_error = SemanticAnalysisError(f"OpenRouter network connection error on {model}: {exc}")
                    continue

                if res.status_code == 429:
                    logger.warning("OpenRouter rate limit on model; trying next fallback", model=model)
                    last_error = RateLimitError(f"OpenRouter rate limit on {model}: {res.text}")
                    continue
                if res.status_code != 200:
                    logger.warning(
                        "OpenRouter API error on model; trying next fallback",
                        model=model,
                        status_code=res.status_code,
                        response=res.text[:200],
                    )
                    last_error = SemanticAnalysisError(
                        f"OpenRouter API error ({res.status_code}) on {model}: {res.text}"
                    )
                    continue

                data = res.json()
                choices = data.get("choices", [])
                if not choices:
                    logger.warning("OpenRouter returned no choices; trying next model", model=model)
                    last_error = InvalidLlmResponseError(f"OpenRouter model {model} returned no choices")
                    continue

                content = choices[0].get("message", {}).get("content", "")
                if not content:
                    logger.warning("OpenRouter returned empty content; trying next model", model=model)
                    last_error = InvalidLlmResponseError(
                        f"OpenRouter model {model} returned empty content"
                    )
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
                    parsed = json.loads(clean_content)
                    self.model_used = model
                    return LLMSemanticAnalysisResponse.model_validate(parsed)
                except (json.JSONDecodeError, Exception) as parse_err:
                    logger.warning("Failed to parse OpenRouter response; trying next model", model=model, error=str(parse_err))
                    last_error = InvalidLlmResponseError(
                        f"Could not parse OpenRouter response as valid schema on {model}: {parse_err}"
                    )
                    continue

        if last_error:
            raise last_error
        raise SemanticAnalysisError(f"All candidate OpenRouter models failed: {self.models}")

