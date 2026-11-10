# Task 7 Brief: Frontend UI Redesign - Remove Priority & Modernize Pipeline Stages

**Files:**
- Modify: `frontend/src/app/(dashboard)/projects/new/page.tsx`
- Modify: `frontend/src/app/(dashboard)/projects/[id]/page.tsx`
- Modify: `frontend/src/app/(dashboard)/projects/page.tsx`
- Modify: `frontend/src/app/(dashboard)/dashboard/page.tsx`

**Interfaces:**
- Form: Remove "Processing Priority" select and form schema fields.
- Detail Page:
  - 4 stages: Media Ingest, Whisper Turbo, Gemini Analysis, Vertical Video Render.
  - Dedicated `PENDING` queue banner / state.
  - Dual-stream download telemetry (video vs audio).
- Projects & Dashboard: Add `PENDING` status badge.

### Steps:
- [ ] **Step 1: Update `frontend/src/app/(dashboard)/projects/new/page.tsx`**

1. Remove `priority: z.number()` from `urlSchema`.
2. Remove `priority` from `UrlFormValues`.
3. In `onUrlSubmit`: omit `priority` from `jobsApi.submitJobUrl` or pass `priority: 0`.
4. In JSX: remove the `<div><label>Processing Priority</label><select {...register("priority")}...></select></div>` block.
5. In helper copy: remove EBU R128 notice. Replace with:
   `"Full video will be streamed, transcribed with Whisper Turbo, and clipped into viral shorts."`

- [ ] **Step 2: Update `frontend/src/app/(dashboard)/projects/[id]/page.tsx`**

1. Update `PIPELINE_STAGES`:
```typescript
const PIPELINE_STAGES = [
  { key: "DOWNLOADING", label: "Media Ingest", desc: "Download & probe source container" },
  { key: "TRANSCRIBING", label: "Whisper Turbo", desc: "Word-level timestamp alignments" },
  { key: "ANALYZING", label: "Gemini Analysis", desc: "Hook scoring & viral copy generation" },
  { key: "RENDERING", label: "Vertical Video Render", desc: "ASS karaoke subtitles & 9:16 layout" },
];
```
2. Update `getStageIndex`:
```typescript
const getStageIndex = (status?: JobStatus | string | null): number => {
  if (!status) return -1;
  if (status === "PENDING" || status === "QUEUED") return -1;
  if (status === "DOWNLOADING") return 0;
  if (status === "TRANSCRIBING" || status === "PREPARING_AUDIO") return 1;
  if (status === "ANALYZING") return 2;
  if (status === "RENDERING") return 3;
  if (status === "COMPLETED") return 4;
  if (status === "FAILED" || status === "CANCELLED") return -1;
  return -1;
};
```
3. Add `PENDING` queue banner when `activeStatus === "PENDING" || activeStatus === "QUEUED"`:
Display an amber/indigo telemetry card above the stages:
```tsx
{(activeStatus === "PENDING" || activeStatus === "QUEUED") && (
  <div className="flex items-center gap-3 p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-300 text-xs">
    <div className="w-2.5 h-2.5 rounded-full bg-amber-400 animate-ping" />
    <span className="font-medium">
      Job is Pending in Queue — Waiting for an available worker in the pool (First-Come, First-Served)
    </span>
  </div>
)}
```
4. Update download progress card to show stream type:
In the `DOWNLOADING` stage card telemetry:
```tsx
{stage.key === "DOWNLOADING" && isCurrent && downloadProgress && (
  <div className="mt-2.5 pt-2 border-t border-indigo-500/20 space-y-1.5">
    <div className="flex items-center justify-between text-[10px]">
      <span className="font-semibold text-indigo-300">
        {downloadProgress.stream_type === "audio" ? "Audio Track" : "Video Stream"} ({downloadProgress.percent}%)
      </span>
      <span className="text-slate-400 font-mono text-[9px]">
        {downloadProgress.downloaded_mb ?? 0}MB / {downloadProgress.total_mb ?? 0}MB
      </span>
    </div>
    <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
      <div
        className="h-full bg-gradient-to-r from-indigo-500 to-cyan-400 transition-all duration-300 rounded-full"
        style={{ width: `${Math.min(100, Math.max(0, downloadProgress.percent))}%` }}
      />
    </div>
    <div className="flex justify-between items-center text-[9px] text-slate-400">
      <span>{downloadProgress.speed || "Streaming..."}</span>
      <span>ETA: {downloadProgress.eta || "calculating..."}</span>
    </div>
  </div>
)}
```
Also update fallback parser in `page.tsx` so `downloadProgress` reads `lastEvent?.data?.download?.stream_type`:
```typescript
const downloadProgress =
  (activeStatus === "DOWNLOADING" && lastEvent?.data?.download)
    ? {
        stream_type: lastEvent.data.download.stream_type || "video",
        percent: Number(lastEvent.data.download.stream_percent ?? lastEvent.data.download.percent ?? 0),
        downloaded_mb: lastEvent.data.download.downloaded_mb ?? 0,
        total_mb: lastEvent.data.download.total_mb ?? 0,
        speed: lastEvent.data.download.speed_str || lastEvent.data.download.speed || "",
        eta: lastEvent.data.download.eta_str || lastEvent.data.download.eta || "",
      }
    : null;
```
Notice this also permanently eliminates the bug where fallback parsed `0MB / 0MB`!

- [ ] **Step 3: Update `projects/page.tsx` and `dashboard/page.tsx`**

In `getStatusBadge`:
Add:
```tsx
case "PENDING":
case "QUEUED":
  return <Badge variant="warning">Pending in Queue</Badge>;
```

- [ ] **Step 4: Build frontend to verify 0 errors**

Run: `cd frontend && pnpm build`

- [ ] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat(ui): modernize pipeline to 4 stages, remove priority select, add PENDING telemetry and stream progress"
```

