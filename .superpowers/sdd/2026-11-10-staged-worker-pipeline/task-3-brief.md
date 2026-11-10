# Task 3 Brief: Direct Media Ingestion into Whisper (Bypassing `loudnorm` Bottleneck)

**Files:**
- Modify: `src/julius/infrastructure/audio/whisper_engine.py:235-260`
- Modify: `src/julius/application/use_cases/ingest_and_prepare_audio.py:95-140`
- Test: `tests/unit/test_whisper_direct_media.py`

**Interfaces:**
- Consumes: Any media container path (`.mp4`, `.mkv`, `.webm`, `.m4a`, `.wav`, etc.)
- Produces: 
  - `WhisperEngine.transcribe(audio_path=media_path)` decodes audio directly in memory via PyAV without raising `CorruptedAudioError`.
  - `IngestAndPrepareAudioUseCase.execute(...)` returns `IngestionResult` with `audio_wav_path = local_source_path` directly, without running the slow FFmpeg `loudnorm` filter or measuring loudness.

### Steps:
- [ ] **Step 1: Write failing unit test for direct MP4 validation**

Create `tests/unit/test_whisper_direct_media.py`:
```python
from pathlib import Path
import pytest
from julius.infrastructure.audio.whisper_engine import WhisperEngine

@pytest.mark.asyncio
async def test_whisper_engine_validates_mp4():
    engine = WhisperEngine()
    test_mp4 = Path("temp/test_sample.mp4")
    if not test_mp4.exists():
        pytest.skip("Test sample MP4 not present")
    # Should not raise CorruptedAudioError on .mp4 file
    await engine._validate_audio_file(test_mp4)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_whisper_direct_media.py -v`

- [ ] **Step 3: Update `whisper_engine.py`**

In `src/julius/infrastructure/audio/whisper_engine.py`:
Add `_validate_audio_file(self, resolved_path: Path)`:
```python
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
```
And in `transcribe()`:
Call `await self._validate_audio_file(resolved_path)` instead of the restrictive `b"RIFF"` check.

- [ ] **Step 4: Update `src/julius/application/use_cases/ingest_and_prepare_audio.py`**

In `IngestAndPrepareAudioUseCase.execute`:
Bypass `extract_and_normalize` and `measure_loudness`:
```python
        # 3. Direct Audio Ingestion: Point directly to downloaded media for PyAV decoding in Whisper
        if progress_callback:
            progress_callback("EXTRACTING_AUDIO", 0.7)

        # Whisper and PyAV decode audio directly from source container with zero CPU loudnorm lag
        audio_path = local_source_path

        # Standard default broadcast loudness metrics without running expensive loudnorm filter
        default_loudness = LoudnessMetrics(
            integrated_loudness=-16.0,
            true_peak=-1.5,
            loudness_range=7.0,
        )

        if progress_callback:
            progress_callback("READY", 1.0)

        return IngestionResult(
            job_id=active_job_id,
            source_path=local_source_path,
            sha256=sha256_hash,
            probe=probe_result,
            audio_wav_path=audio_path,
            loudness=default_loudness,
        )
```

- [ ] **Step 5: Run tests to verify**

Run: `.venv\Scripts\pytest tests/unit/test_whisper_direct_media.py tests/unit/test_whisper_engine.py -v`

- [ ] **Step 6: Commit**

```bash
git add src/julius/infrastructure/audio/whisper_engine.py src/julius/application/use_cases/ingest_and_prepare_audio.py tests/unit/test_whisper_direct_media.py
git commit -m "perf(audio): bypass ffmpeg loudnorm and allow direct media ingestion to faster-whisper"
```

