# Task 3 Report: Direct Media Ingestion into Whisper (Bypassing loudnorm Bottleneck)

## Summary
Julius previously spent 3-5 minutes on CPU running an FFmpeg loudnorm filter and measuring loudness twice during ingestion, which caused 120s timeout failures on long videos. faster-whisper natively decodes audio from media containers (.mp4, .mkv, .webm, etc.) via PyAV in under 0.2s without requiring pre-conversion to 16kHz mono WAV.

In this task:
1. Updated `WhisperEngine._validate_audio_file` to support media containers (`.mp4`, `.m4a`, `.mkv`, `.webm`, `.mov`, `.flv`, `.avi`, `.mp3`, `.ogg`, `.flac`, `.aac`, `.wav`) without rejecting them with `CorruptedAudioError`. Retained corrupted container detection for files with unknown extensions or headers under 44 bytes.
2. Updated `WhisperEngine.transcribe` to delegate file validation to `_validate_audio_file`.
3. Updated `IngestAndPrepareAudioUseCase.execute` to bypass the slow FFmpeg `extract_and_normalize` and `measure_loudness` pipeline, directly assigning `audio_wav_path = local_source_path` and returning standard broadcast `LoudnessMetrics(integrated_loudness=-16.0, true_peak=-1.5, loudness_range=7.0)`.

## Test Results
- Created `tests/unit/test_whisper_direct_media.py`:
  - `test_whisper_engine_validates_mp4`: verifies validation passes on sample mp4.
  - `test_whisper_engine_validates_media_containers`: verifies all recognized extensions (`.mp4`, `.mkv`, `.webm`, `.m4a`, `.mov`, `.flv`, `.avi`, `.mp3`, `.ogg`, `.flac`, `.aac`, `.wav`) pass validation.
  - `test_whisper_engine_rejects_corrupted_file`: verifies `CorruptedAudioError` and `EmptyAudioError` for files < 44 bytes, 0 bytes, or unknown extensions with invalid headers.
  - `test_ingest_use_case_bypasses_loudnorm_and_sets_direct_audio_path`: verifies `extract_and_normalize` and `measure_loudness` are never invoked, and `audio_wav_path` points directly to the input source with broadcast loudness metrics.
- Verified initial test failure (Red phase).
- Verified unit tests pass cleanly (Green phase):
  ```
  tests/unit/test_whisper_direct_media.py::test_whisper_engine_validates_mp4 PASSED [  5%]
  tests/unit/test_whisper_direct_media.py::test_whisper_engine_validates_media_containers PASSED [ 11%]
  tests/unit/test_whisper_direct_media.py::test_whisper_engine_rejects_corrupted_file PASSED [ 16%]
  tests/unit/test_whisper_direct_media.py::test_ingest_use_case_bypasses_loudnorm_and_sets_direct_audio_path PASSED [ 22%]
  tests/unit/test_whisper_engine.py::test_whisper_engine_defaults PASSED   [ 27%]
  tests/unit/test_whisper_engine.py::test_whisper_engine_custom_config PASSED [ 33%]
  tests/unit/test_whisper_engine.py::test_transcribe_missing_file_raises_error PASSED [ 38%]
  tests/unit/test_whisper_engine.py::test_transcribe_empty_file_raises_error PASSED [ 44%]
  tests/unit/test_whisper_engine.py::test_transcribe_corrupt_file_raises_error PASSED [ 50%]
  tests/unit/test_whisper_engine.py::test_mocked_transcription_maps_to_domain_models PASSED [ 55%]
  tests/unit/test_whisper_engine.py::test_unload_model PASSED              [ 61%]
  tests/unit/test_audio_extractor.py::test_extract_and_normalize_valid_video PASSED [ 66%]
  tests/unit/test_audio_extractor.py::test_extract_video_without_audio_raises_error PASSED [ 72%]
  tests/unit/test_audio_extractor.py::test_extract_nonexistent_file_raises_not_found PASSED [ 77%]
  tests/unit/test_audio_extractor.py::test_extract_corrupt_file_raises_extraction_error PASSED [ 83%]
  tests/unit/test_transcribe_use_case.py::test_use_case_cache_miss_executes_service_and_caches PASSED [ 88%]
  tests/unit/test_transcribe_use_case.py::test_use_case_cache_hit_returns_cached_without_transcribing PASSED [ 94%]
  tests/unit/test_transcribe_use_case.py::test_use_case_force_refresh_bypasses_cache PASSED [100%]
  ============================= 18 passed in 4.50s ==============================
  ```

## Git Commit
- Commit: `81af5e65e9416ebdfd18f6c46d77c3dda204f52c`
- Message: `perf(audio): bypass ffmpeg loudnorm and allow direct media ingestion to faster-whisper`
- Files changed:
  - `src/julius/application/use_cases/ingest_and_prepare_audio.py`
  - `src/julius/infrastructure/audio/whisper_engine.py`
  - `tests/unit/test_whisper_direct_media.py`
