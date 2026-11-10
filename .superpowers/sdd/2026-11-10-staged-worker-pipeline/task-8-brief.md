# Task 8 Brief: Full End-to-End Verification & Launcher Configuration

**Files:**
- Modify: `start_julius.bat`
- Full test suites: backend pytest & frontend pnpm build

**Steps:**
1. Update `start_julius.bat` line 65:
   Configure staged worker pool parameters:
   `julius worker start --download-workers 2 --transcribe-workers 1 --analyze-workers 4 --render-workers 1`
2. Run backend pytest suite:
   `.venv\Scripts\pytest tests/unit tests/integration -v`
3. Run frontend build:
   `cd frontend && pnpm build`
4. Verify end-to-end alignment.
5. Commit with:
   `git add start_julius.bat`
   `git commit -m "chore: configure staged worker concurrency in start_julius launcher"`

