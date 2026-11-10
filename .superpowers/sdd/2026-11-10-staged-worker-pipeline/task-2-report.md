# Task 2 Report: Downloader Dual-Stream Telemetry (Video vs Audio DASH Passes)

## Summary
YouTube videos download in two DASH passes: a video stream pass followed by an audio stream pass. Previously, this caused the progress bar to reset from 100% back to 0% upon switching from video to audio stream.

In this task:
1. Implemented `_inspect_stream_type(d: dict[str, Any]) -> str` on `MediaDownloader` to classify stream events as `"video"`, `"audio"`, or `"unknown"` based on `info_dict` (`vcodec` and `acodec`) and filename markers.
2. Implemented `_build_progress_hook` with smooth DASH dual-stream progress scaling:
   - Video pass scales smoothly from `0.0` to `0.85`.
   - Audio pass scales smoothly from `0.85` to `1.0`.
   - Non-DASH / unknown streams pass through `0.0` to `1.0`.
   - Stream finishes are scaled accordingly (`0.85` for video, `1.0` for audio).
3. Enriched telemetry dictionary passed to `progress_callback` with `stream_type`, `stream_percent`, `speed_bps`, `eta_seconds`, and legacy string representations.
4. Maintained flexible callback invocation supporting `(fraction, meta)`, `(fraction)`, and `("INGESTING", fraction, meta)`.

## Test Results
- Created `tests/unit/test_downloader_telemetry.py`:
  - `test_downloader_stream_type_detection`: verified stream type detection for video and audio info dicts.
  - `test_downloader_stream_type_fallback_filename`: verified format filename fallback.
  - `test_downloader_progress_hook_scaling`: verified scaling across video (0.0 -> 0.85) and audio (0.85 -> 1.0) passes.
- Verified initial test failure (Step 2 - Red phase).
- Verified tests pass cleanly (Step 4 - Green phase):
  ```
  tests/unit/test_downloader.py::test_ingest_local_valid_mp4 PASSED
  tests/unit/test_downloader.py::test_ingest_unsupported_format PASSED
  tests/unit/test_downloader.py::test_ingest_nonexistent_local_file PASSED
  tests/unit/test_downloader.py::test_ingest_file_exceeds_size_limit PASSED
  tests/unit/test_downloader.py::test_compute_sha256_streaming PASSED
  tests/unit/test_downloader.py::test_ingest_youtube_url_mocked PASSED
  tests/unit/test_downloader_telemetry.py::test_downloader_stream_type_detection PASSED
  tests/unit/test_downloader_telemetry.py::test_downloader_stream_type_fallback_filename PASSED
  tests/unit/test_downloader_telemetry.py::test_downloader_progress_hook_scaling PASSED
  ============================== 9 passed in 0.71s ==============================
  ```

## Git Commit
- Commit: `c0ac5e3162bad0f91cb47050fec440eba2c61bc8`
- Message: `feat(media): distinguish video and audio DASH streams in download hook`
- Files changed:
  - `src/julius/infrastructure/media/downloader.py`
  - `tests/unit/test_downloader_telemetry.py`
