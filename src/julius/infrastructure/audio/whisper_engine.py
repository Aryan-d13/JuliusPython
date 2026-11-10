"""High-Performance Multilingual Whisper Transcription Engine.

Provides GPU-accelerated speech-to-text with CTranslate2 (faster-whisper),
word-level alignment, Silero VAD filtering, automatic language detection,
Devanagari preservation for Hindi, and seamless CPU fallback.
"""

import asyncio
import gc
import os
import sys
from pathlib import Path

import aiofiles
import ctranslate2
from faster_whisper import WhisperModel

from julius.core.logging import get_logger
from julius.domain.interfaces.transcriber import ITranscriptionService
from julius.domain.models.transcript import (
    TranscriptEntity,
    TranscriptSegment,
    WordTiming,
)

logger = get_logger("julius.audio.whisper")


class WhisperError(Exception):
    """Base exception for Whisper transcription failures."""


class ModelLoadingError(WhisperError):
    """Raised when the Whisper model cannot be downloaded or initialized."""


class CudaInitializationError(WhisperError):
    """Raised when CUDA runtime or acceleration libraries fail to load."""


class CudaOutOfMemoryError(WhisperError):
    """Raised when GPU VRAM is exhausted during Whisper operations."""


class UnsupportedComputeTypeError(WhisperError):
    """Raised when requested quantization compute type is not supported by device."""


class CorruptedAudioError(WhisperError):
    """Raised when audio data cannot be decoded by the audio parser."""


class EmptyAudioError(WhisperError):
    """Raised when input audio file contains zero bytes."""


class TranscriptionError(WhisperError):
    """Raised when an unrecoverable failure occurs during inference."""


def _configure_windows_cuda_dlls() -> None:
    """Discovers and registers pip-installed NVIDIA CUDA/cuDNN DLLs on Windows."""
    if sys.platform != "win32":
        return
    import site

    candidate_bases = list(site.getsitepackages())
    candidate_bases.append(str(Path(sys.executable).parent.parent / "Lib" / "site-packages"))

    bin_dirs = []
    for base in candidate_bases:
        nvidia_dir = Path(base) / "nvidia"
        if nvidia_dir.exists():
            for bin_dir in nvidia_dir.glob("*/bin"):
                try:
                    os.add_dll_directory(str(bin_dir))
                except (OSError, ValueError):
                    pass
                bin_dirs.append(str(bin_dir))

    if bin_dirs:
        os.environ["PATH"] = ";".join(bin_dirs) + ";" + os.environ.get("PATH", "")


class WhisperEngine(ITranscriptionService):
    """High-performance faster-whisper transcription engine implementing ITranscriptionService."""

    def __init__(
        self,
        model_name: str = "large-v3-turbo",
        device: str = "auto",
        compute_type: str = "auto",
        beam_size: int = 5,
        vad_filter: bool = True,
        download_root: Path | None = Path("./temp/models"),
    ):
        self.model_name = model_name
        self.requested_device = device
        self.requested_compute_type = compute_type
        self.beam_size = beam_size
        self.vad_filter = vad_filter
        self.download_root = Path(download_root) if download_root else None

        self._model: WhisperModel | None = None
        self.actual_device: str | None = None
        self.actual_compute_type: str | None = None

        _configure_windows_cuda_dlls()

    @property
    def device(self) -> str:
        """Returns the actual active execution device or requested fallback."""
        return self.actual_device or self.requested_device

    @property
    def compute_type(self) -> str:
        """Returns the actual active compute type or requested fallback."""
        return self.actual_compute_type or self.requested_compute_type

    @property
    def is_model_loaded(self) -> bool:
        """Indicates whether the Whisper model weights are currently loaded in memory."""
        return self._model is not None

    def _resolve_hardware(self) -> tuple[str, str]:
        """Resolves optimal device and compute type based on hardware availability."""
        has_cuda = False
        try:
            has_cuda = ctranslate2.get_cuda_device_count() > 0
        except (RuntimeError, ValueError, OSError, AttributeError) as exc:
            logger.debug("Failed to query CUDA device count", error=str(exc))

        if self.requested_device == "cuda" or (self.requested_device == "auto" and has_cuda):
            device = "cuda"
            compute_type = (
                "float16" if self.requested_compute_type == "auto" else self.requested_compute_type
            )
        else:
            device = "cpu"
            compute_type = (
                "int8" if self.requested_compute_type == "auto" else self.requested_compute_type
            )

        return device, compute_type

    def _load_model(self) -> WhisperModel:
        """Instantiates WhisperModel with graceful fallback from CUDA to CPU on error."""
        if self._model is not None:
            return self._model

        target_device, target_compute_type = self._resolve_hardware()

        if self.download_root:
            self.download_root.mkdir(parents=True, exist_ok=True)

        # Attempt primary hardware loading
        try:
            logger.info(
                "Loading Whisper model",
                model=self.model_name,
                device=target_device,
                compute_type=target_compute_type,
            )
            model = WhisperModel(
                self.model_name,
                device=target_device,
                compute_type=target_compute_type,
                download_root=str(self.download_root) if self.download_root else None,
            )
            self._model = model
            self.actual_device = target_device
            self.actual_compute_type = target_compute_type
            return model

        except Exception as exc:
            err_str = str(exc)
            is_cuda_err = target_device == "cuda" and any(
                k in err_str.lower() for k in ("cublas", "cudnn", "cuda", "out of memory", "oom")
            )

            if is_cuda_err:
                logger.warning(
                    "CUDA initialization failed or VRAM exhausted; falling back to CPU execution",
                    error=err_str,
                )
                try:
                    cpu_compute = "int8"
                    model = WhisperModel(
                        self.model_name,
                        device="cpu",
                        compute_type=cpu_compute,
                        download_root=str(self.download_root) if self.download_root else None,
                    )
                    self._model = model
                    self.actual_device = "cpu"
                    self.actual_compute_type = cpu_compute
                    logger.info(
                        "Successfully loaded Whisper model on CPU fallback",
                        compute_type=cpu_compute,
                    )
                    return model
                except Exception as cpu_exc:
                    raise ModelLoadingError(
                        f"Failed to load Whisper model on CPU fallback: {cpu_exc}"
                    ) from cpu_exc

            raise ModelLoadingError(
                f"Failed to load Whisper model '{self.model_name}': {exc}"
            ) from exc

    def unload_model(self) -> None:
        """Releases model weights from GPU/RAM to free resources."""
        if self._model is not None:
            logger.info("Unloading Whisper model from memory", device=self.actual_device)
            del self._model
            self._model = None
            self.actual_device = None
            self.actual_compute_type = None
            gc.collect()

    async def _validate_audio_file(self, resolved_path: Path) -> None:
        if not resolved_path.exists():
            raise FileNotFoundError(f"Audio file not found: {resolved_path}")

        file_size = resolved_path.stat().st_size
        if file_size == 0:
            raise EmptyAudioError(f"Audio file is empty (0 bytes): {resolved_path}")

        if file_size < 44:
            raise CorruptedAudioError(
                f"Audio file header is too small ({file_size} bytes): {resolved_path}"
            )

        valid_extensions = {
            ".wav", ".mp4", ".m4a", ".mkv", ".webm", ".mov", ".flv", ".avi",
            ".mp3", ".ogg", ".flac", ".aac"
        }
        if resolved_path.suffix.lower() in valid_extensions:
            return

        async with aiofiles.open(resolved_path, "rb") as f:
            header = await f.read(4)
            if header not in (b"RIFF", b"OggS", b"fLaC", b"\xff\xfb", b"\xff\xf3", b"FORM", b"\x1a\x45\xdf\xa3"):
                raise CorruptedAudioError(
                    f"Audio file does not have a recognized audio container header: {resolved_path}"
                )

    async def transcribe(
        self,
        audio_path: Path,
        language: str | None = None,
    ) -> TranscriptEntity:
        """Transcribes normalized audio into a structured TranscriptEntity with word-level alignment.

        Args:
            audio_path: Path to audio file or media container (.mp4, .mkv, .wav, etc.).
            language: Optional language code ('en', 'hi') or None for automatic detection.

        Returns:
            TranscriptEntity with word timings and detected language metadata.
        """
        resolved_path = Path(audio_path).resolve()
        await self._validate_audio_file(resolved_path)

        lang_arg = None if language in (None, "auto", "") else language.strip().lower()

        logger.info(
            "Starting speech transcription",
            path=str(resolved_path),
            language_requested=lang_arg or "auto-detect",
        )

        def _execute_transcription():
            model = self._load_model()
            try:
                segments_iterable, info = model.transcribe(
                    str(resolved_path),
                    language=lang_arg,
                    beam_size=self.beam_size,
                    vad_filter=self.vad_filter,
                    word_timestamps=True,
                )
                segments_list = list(segments_iterable)
                return segments_list, info
            except Exception as exc:
                err_lower = str(exc).lower()
                is_cuda_err = self.actual_device == "cuda" and any(
                    k in err_lower for k in ("cublas", "cudnn", "cuda", "out of memory", "oom")
                )
                if is_cuda_err:
                    logger.warning(
                        "CUDA failure during transcription inference; falling back to CPU",
                        error=str(exc),
                    )
                    self.unload_model()
                    self.requested_device = "cpu"
                    self.requested_compute_type = "int8"
                    cpu_model = self._load_model()
                    segments_iterable, info = cpu_model.transcribe(
                        str(resolved_path),
                        language=lang_arg,
                        beam_size=self.beam_size,
                        vad_filter=self.vad_filter,
                        word_timestamps=True,
                    )
                    segments_list = list(segments_iterable)
                    return segments_list, info

                raise TranscriptionError(f"Whisper inference error: {exc}") from exc

        try:
            raw_segments, info = await asyncio.to_thread(_execute_transcription)
        except (WhisperError, FileNotFoundError):
            raise
        except Exception as exc:
            raise TranscriptionError(f"Transcription failed: {exc}") from exc

        # Map to Julius domain entities
        parsed_segments: list[TranscriptSegment] = []
        for idx, seg in enumerate(raw_segments):
            words: list[WordTiming] = []
            if seg.words:
                for w in seg.words:
                    clean_word = w.word.strip()
                    if not clean_word:
                        continue
                    w_start = round(max(0.0, float(w.start)), 3)
                    w_end = round(max(w_start, float(w.end)), 3)
                    prob = (
                        round(float(w.probability), 3)
                        if hasattr(w, "probability") and w.probability is not None
                        else 1.0
                    )
                    words.append(
                        WordTiming(
                            word=clean_word,
                            start=w_start,
                            end=w_end,
                            probability=prob,
                        )
                    )

            parsed_segments.append(
                TranscriptSegment(
                    id=idx,
                    start=round(float(seg.start), 3),
                    end=round(float(seg.end), 3),
                    text=seg.text.strip(),
                    words=words,
                )
            )

        duration = (
            round(float(info.duration), 3) if hasattr(info, "duration") and info.duration else 0.0
        )
        if duration == 0.0 and parsed_segments:
            duration = parsed_segments[-1].end

        lang_prob = (
            round(float(info.language_probability), 3)
            if hasattr(info, "language_probability")
            else None
        )

        transcript = TranscriptEntity(
            language=info.language,
            language_probability=lang_prob,
            duration=duration,
            segments=parsed_segments,
        )

        logger.info(
            "Transcription completed successfully",
            detected_language=transcript.language,
            language_probability=transcript.language_probability,
            duration=transcript.duration,
            segment_count=len(transcript.segments),
            word_count=len(transcript.full_text.split()),
        )

        return transcript
