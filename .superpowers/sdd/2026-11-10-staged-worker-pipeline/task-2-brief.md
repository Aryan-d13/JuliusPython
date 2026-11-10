# Task 2 Brief: Downloader Dual-Stream Telemetry (Video vs Audio DASH Passes)

**Files:**
- Modify: `src/julius/infrastructure/media/downloader.py:173-245`
- Test: `tests/unit/test_downloader_telemetry.py`

**Interfaces:**
- Consumes: `yt_dlp` hook dictionary
- Produces: `progress_callback("INGESTING", fraction, meta)` where `meta` includes:
  - `stream_type: "video" | "audio"`
  - `downloaded_bytes: int`
  - `total_bytes: int`
  - `speed_bps: float`
  - `eta_seconds: float`

### Steps:
- [ ] **Step 1: Write failing unit test for dual-stream detection**

Create `tests/unit/test_downloader_telemetry.py`:
```python
from julius.infrastructure.media.downloader import MediaDownloader

def test_downloader_stream_type_detection():
    downloader = MediaDownloader()
    # Video stream hook payload
    video_d = {
        "status": "downloading",
        "info_dict": {"vcodec": "av01.0.05M.08", "acodec": "none"},
        "downloaded_bytes": 1000,
        "total_bytes": 5000,
    }
    stream_type_v = downloader._inspect_stream_type(video_d)
    assert stream_type_v == "video"

    # Audio stream hook payload
    audio_d = {
        "status": "downloading",
        "info_dict": {"vcodec": "none", "acodec": "mp4a.40.2"},
        "downloaded_bytes": 500,
        "total_bytes": 1000,
    }
    stream_type_a = downloader._inspect_stream_type(audio_d)
    assert stream_type_a == "audio"

def test_downloader_stream_type_fallback_filename():
    downloader = MediaDownloader()
    d_f1 = {"status": "downloading", "filename": "video.f398.mp4"}
    assert downloader._inspect_stream_type(d_f1) in ("video", "unknown")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_downloader_telemetry.py -v`

- [ ] **Step 3: Implement `_inspect_stream_type` and dual-stream progress smoothing**

In `src/julius/infrastructure/media/downloader.py`:
1. Add helper method:
```python
def _inspect_stream_type(self, d: dict[str, Any]) -> str:
    info = d.get("info_dict") or {}
    vcodec = info.get("vcodec")
    acodec = info.get("acodec")
    if vcodec and vcodec != "none" and (not acodec or acodec == "none"):
        return "video"
    if acodec and acodec != "none" and (not vcodec or vcodec == "none"):
        return "audio"
    filename = d.get("filename") or ""
    if ".f" in filename:
        # yt-dlp format ids often have video vs audio tags
        if "audio" in filename.lower() or "m4a" in filename.lower():
            return "audio"
    return "video" if vcodec and vcodec != "none" else "unknown"
```
2. In `_progress_hook`:
   - Determine `stream_type = self._inspect_stream_type(d)`
   - Scale video progress (0.0 to 0.85), audio progress (0.85 to 1.0) or pass the raw stream progress with `stream_type`:
   ```python
   meta = {
       "stream_type": stream_type,
       "downloaded_bytes": downloaded,
       "total_bytes": total,
       "speed_bps": d.get("speed"),
       "eta_seconds": d.get("eta"),
       "stream_percent": round(downloaded / total * 100, 1) if total else 0.0,
   }
   ```
   - If stream is video: `fraction = (downloaded / total) * 0.85` if total else 0.0
   - If stream is audio: `fraction = 0.85 + (downloaded / total) * 0.15` if total else 0.85
   - Pass `fraction` and `meta` to `progress_callback("INGESTING", fraction, meta)`

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_downloader_telemetry.py -v`

- [ ] **Step 5: Commit**

```bash
git add src/julius/infrastructure/media/downloader.py tests/unit/test_downloader_telemetry.py
git commit -m "feat(media): distinguish video and audio DASH streams in download hook"
```

