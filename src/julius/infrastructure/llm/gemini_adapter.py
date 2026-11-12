"""Google Gemini Semantic Content Intelligence Adapter.

Implements ISemanticAnalyzer using the official Google GenAI SDK (google-genai).
Extracts high-retention short-form video clip candidates with grounded timestamps,
structured Pydantic schemas, and exponential backoff retry handling.
"""

import json
from uuid import uuid4

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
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
from julius.infrastructure.llm.schemas import (
    LLMClipCandidate,
    LLMSemanticAnalysisResponse,
)

logger = get_logger("julius.llm.gemini")

CLIP_LIST_JSON_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "start": {"type": "number"},
            "end": {"type": "number"},
            "score": {"type": "integer"},
            "reasoning": {"type": "string"},
            "pov_en": {"type": "string"},
            "pov_hi": {"type": "string"},
            "text": {"type": "string"},
        },
        "required": ["start", "end", "score", "reasoning", "pov_en", "pov_hi", "text"],
    },
}


def repair_json_string(text: str) -> str:
    """Repairs markdown codeblocks and syntax anomalies using json_repair."""
    if not text:
        return "{}"
    cleaned = text.strip()
    if cleaned.startswith("```"):
        first_newline = cleaned.find("\n")
        if first_newline != -1:
            cleaned = cleaned[first_newline + 1 :]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()
    try:
        import json_repair
        return json_repair.repair_json(cleaned)
    except Exception:
        return cleaned


PRIMARY_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODEL = "gemini-3.1-flash-lite"


class GeminiSemanticAdapter(ISemanticAnalyzer):
    """Google Gemini implementation of ISemanticAnalyzer with multi-model fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        fallback_model: str | None = None,
        chunker: TranscriptChunker | None = None,
        ranker: ClipRanker | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.gemini_api_key
        self.model_name = model_name or settings.gemini_model or PRIMARY_GEMINI_MODEL
        self.fallback_model = fallback_model or FALLBACK_GEMINI_MODEL
        self.model_used = self.model_name
        self.chunker = chunker or TranscriptChunker()
        self.ranker = ranker or ClipRanker()

        self._client: genai.Client | None = None
        if self.api_key:
            self._client = genai.Client(api_key=self.api_key)

    @property
    def client(self) -> genai.Client:
        """Lazily verifies and returns the GenAI client."""
        if not self.api_key:
            raise MissingApiKeyError(
                "Google Gemini API key not configured. Set the GEMINI_API_KEY environment variable."
            )
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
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

        # If transcript duration is shorter than minimum clip duration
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
            "Starting Gemini semantic transcript analysis",
            job_id=job_id,
            model=self.model_name,
            duration=transcript.duration,
            segments=len(transcript.segments),
            language=transcript.language,
        )

        raw_candidates = []
        system_instruction = VIRAL_ANALYSIS_SYSTEM_PROMPT.format(
            min_duration=min_duration_seconds,
            max_duration=max_duration_seconds,
            top_n=max_clips,
            max_clips=max_clips,
        )

        # High-Speed Full Context: evaluate the entire video in a single fast call (3-5s)
        # instead of multi-chunk loops. Fallback to chunker only for extreme recordings (>8000 segments, ~6+ hours).
        if len(transcript.segments) <= 8000:
            formatted_segments = transcript.formatted_text
            user_prompt = f"""TARGET CLIP DURATION: {min_duration_seconds:.0f} to {max_duration_seconds:.0f} seconds.
PRIMARY DETECTED LANGUAGE: {transcript.language or 'auto'}

Full Transcript:
{transcript.full_text}

Transcript Chunks with Timestamps:
{formatted_segments}

Your task is to identify the TOP {max_clips} most engaging segments suitable for a viral video.
Remember:
- Return exactly {max_clips} clips if possible.
- Each clip MUST be between {min_duration_seconds:.0f}s and {max_duration_seconds:.0f}s.
- Generate both "pov_en" (5-6 words, max 7) and "pov_hi" (in Devanagari script, 5-6 words, max 7) for every clip.
"""
            chunk_response = await self._call_gemini_with_retry(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
            )
            raw_candidates.extend(chunk_response.clips)
        else:
            # Fallback to chunker for extremely long recordings (> 6 hours)
            chunks = self.chunker.chunk_transcript(transcript)
            for chunk in chunks:
                user_prompt = format_transcript_for_analysis(
                    segments_text_with_timestamps=chunk.formatted_text,
                    min_duration=min_duration_seconds,
                    max_duration=max_duration_seconds,
                    max_clips=max_clips,
                    language_hint=transcript.language,
                )
                chunk_response = await self._call_gemini_with_retry(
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

            # Enforce non-trivial positive duration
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
            "Gemini semantic analysis complete",
            job_id=job_id,
            discovered_candidates=len(raw_candidates),
            final_clips_selected=len(final_clips),
        )
        return final_clips

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1.5, min=2, max=10),
        retry=retry_if_exception_type((RateLimitError, TimeoutError, genai_errors.ServerError)),
        reraise=True,
    )
    async def _call_gemini_with_retry(
        self,
        system_instruction: str,
        user_prompt: str,
    ) -> LLMSemanticAnalysisResponse:
        """Executes Gemini API invocation with model fallback (3.5-flash-lite -> 3.1-flash-lite)."""
        models_to_try = [self.model_name]
        if self.fallback_model and self.fallback_model not in models_to_try:
            models_to_try.append(self.fallback_model)

        last_error = None
        for model in models_to_try:
            try:
                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_json_schema=CLIP_LIST_JSON_SCHEMA,
                    temperature=0.3,
                )

                logger.debug("Dispatching content generation to Gemini", model=model)
                response = await self.client.aio.models.generate_content(
                    model=model,
                    contents=user_prompt,
                    config=config,
                )

                raw_text = (getattr(response, "text", "") or "").strip()
                if not raw_text:
                    raise InvalidLlmResponseError(f"Gemini model {model} returned empty response text")

                repaired = repair_json_string(raw_text)
                try:
                    data = json.loads(repaired)
                except Exception:
                    import json_repair
                    data = json_repair.loads(raw_text)

                res = None
                if isinstance(data, list):
                    res = LLMSemanticAnalysisResponse(
                        clips=[LLMClipCandidate.model_validate(c) for c in data]
                    )
                elif isinstance(data, dict):
                    res = LLMSemanticAnalysisResponse.model_validate(data)

                if res is None or not res.clips:
                    raise InvalidLlmResponseError(f"Gemini model {model} returned zero clip candidates")

                self.model_used = model
                return res

            except (MissingApiKeyError,):
                raise
            except json.JSONDecodeError as exc:
                logger.warning(
                    "Failed to decode JSON from Gemini response; trying next model if available",
                    model=model,
                    error=str(exc),
                )
                last_error = InvalidLlmResponseError(f"Gemini model {model} output could not be parsed: {exc}")
                continue
            except Exception as exc:
                err_msg = str(exc).lower()
                logger.warning(
                    "Gemini error encountered on model; trying next model if available",
                    model=model,
                    error=str(exc),
                )
                if "429" in err_msg or "quota" in err_msg or "rate limit" in err_msg:
                    last_error = RateLimitError(f"Gemini rate limit on {model}: {exc}")
                else:
                    last_error = exc
                continue

        if last_error:
            if isinstance(last_error, (RateLimitError, InvalidLlmResponseError)):
                raise last_error
            raise SemanticAnalysisError(f"All Gemini models ({models_to_try}) failed: {last_error}") from last_error
        raise SemanticAnalysisError(f"Gemini generation returned no output across models {models_to_try}")
