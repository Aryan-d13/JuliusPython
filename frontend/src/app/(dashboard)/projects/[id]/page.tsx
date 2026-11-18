"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Copy,
  Check,
  RotateCw,
  XCircle,
  Play,
  Download,
  Sparkles,
  Radio,
  FileVideo,
  Globe,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Loader2,
} from "lucide-react";
import { useJob, useJobResults, useCancelJob, useRetryJob } from "@/hooks/use-jobs";
import { useJobEvents } from "@/hooks/use-job-events";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { SafeVideoPlayer } from "@/components/ui/safe-video-player";
import { formatDuration, formatRelativeTime, getJobDisplayTitle, downloadClipFile } from "@/lib/utils";
import { JobStatus, RenderedClip } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";

const PIPELINE_STAGES = [
  { key: "DOWNLOADING", label: "Media Ingest", desc: "Download & probe source container" },
  { key: "TRANSCRIBING", label: "Whisper Turbo", desc: "Word-level timestamp alignments" },
  { key: "ANALYZING", label: "Gemini Analysis", desc: "Hook scoring & viral copy generation" },
  { key: "RENDERING", label: "Vertical Video Render", desc: "ASS karaoke subtitles & 9:16 layout" },
];

function ProjectDetailContent() {
  const params = useParams();
  const jobId = Array.isArray(params?.id) ? params.id[0] : (params?.id as string);

  const { data: job, isLoading, refetch } = useJob(jobId);

  const { connectionStatus, lastEvent, reconnect } = useJobEvents({
    jobId,
    initialJob: job,
    enabled: Boolean(jobId),
  });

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

  // Compare job vs lastEvent to determine authoritative state:
  // 1. If job entity is in terminal state (COMPLETED, FAILED, CANCELLED), job ALWAYS wins.
  // 2. If job entity has advanced to a higher stage index than lastEvent, job wins.
  // 3. Otherwise, if lastEvent is active and valid, use lastEvent for real-time sub-stage telemetry.
  const jobStageIdx = getStageIndex(job?.status);
  const eventStageIdx = getStageIndex(lastEvent?.status);
  const isJobTerminal = ["COMPLETED", "FAILED", "CANCELLED"].includes(job?.status || "");
  const useEvent =
    Boolean(lastEvent) &&
    !isJobTerminal &&
    eventStageIdx >= jobStageIdx;

  const activeStatus: JobStatus = (
    useEvent ? (lastEvent?.status || job?.status || "QUEUED") : (job?.status || "QUEUED")
  ) as JobStatus;

  const activeStage: string | null = useEvent
    ? (lastEvent?.current_stage ?? job?.current_stage ?? null)
    : (job?.current_stage ?? lastEvent?.current_stage ?? null);

  const activeProgress: number = useEvent
    ? (typeof lastEvent?.stage_progress === "number" ? lastEvent.stage_progress : (job?.stage_progress ?? 0))
    : (job?.stage_progress ?? (typeof lastEvent?.stage_progress === "number" ? lastEvent.stage_progress : 0));

  const activeErrorMessage: string | null =
    activeStatus === "FAILED"
      ? String(
          (useEvent ? lastEvent?.data?.error || lastEvent?.data?.error_message || lastEvent?.details?.error : null) ||
          job?.error_message ||
          "Processing failed"
        )
      : job?.error_message ?? null;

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

  const isCompleted = activeStatus === "COMPLETED" || job?.status === "COMPLETED";
  const isRendering = activeStatus === "RENDERING" || job?.status === "RENDERING";

  const { data: results, isLoading: isLoadingResults } = useJobResults(
    jobId,
    isCompleted || isRendering
  );

  const cancelMutation = useCancelJob();
  const retryMutation = useRetryJob();

  // Modal Video Player State
  const [selectedClip, setSelectedClip] = React.useState<RenderedClip | null>(null);
  const [modalBlobUrl, setModalBlobUrl] = React.useState<string | null>(null);
  const [isModalBuffering, setIsModalBuffering] = React.useState<boolean>(true);
  const [bufferPercent, setBufferPercent] = React.useState<number>(0);
  const [videoLoadError, setVideoLoadError] = React.useState(false);
  const [copiedId, setCopiedId] = React.useState(false);
  const [copiedHook, setCopiedHook] = React.useState<string | null>(null);

  const handleCopyId = () => {
    if (!jobId) return;
    navigator.clipboard.writeText(jobId);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 2000);
    toast.info("Copied to clipboard", jobId);
  };

  const handleCopyHook = (hook: string) => {
    navigator.clipboard.writeText(hook);
    setCopiedHook(hook);
    setTimeout(() => setCopiedHook(null), 2000);
    toast.info("Hook copied", hook);
  };

  const currentStageIndex = getStageIndex(activeStatus);

  if (isLoading && !job) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-indigo-500" />
          <p className="text-xs text-[#94A3B8]">Loading project details...</p>
        </div>
      </div>
    );
  }

  if (!job) {
    return (
      <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D] p-12 text-center">
        <AlertTriangle className="mx-auto h-10 w-10 text-amber-400 mb-3" />
        <h3 className="text-base font-semibold text-white">Project Not Found</h3>
        <p className="text-xs text-[#94A3B8] mt-1 mb-6">
          The requested video processing job does not exist or has been deleted.
        </p>
        <Link href="/projects">
          <Button variant="secondary" size="sm">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Projects
          </Button>
        </Link>
      </div>
    );
  }

  const isTerminal = activeStatus === "COMPLETED" || activeStatus === "FAILED" || activeStatus === "CANCELLED";
  const sourceTitle = getJobDisplayTitle(job);

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link href="/projects">
            <button className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#1E2638] bg-[#0F131D] text-[#94A3B8] hover:text-white transition-colors">
              <ArrowLeft className="h-4 w-4" />
            </button>
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-xl font-bold tracking-tight text-white truncate max-w-lg">
                {sourceTitle}
              </h2>
              {job.source_url ? (
                <Globe className="h-4 w-4 text-[#64748B] shrink-0" />
              ) : (
                <FileVideo className="h-4 w-4 text-[#64748B] shrink-0" />
              )}
            </div>
            <div className="flex items-center gap-2 mt-1 text-xs text-[#64748B]">
              <span className="font-mono text-[11px] text-slate-400">{job.id}</span>
              <button
                onClick={handleCopyId}
                className="hover:text-white transition-colors p-0.5"
                title="Copy Job ID"
              >
                {copiedId ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
              </button>
              <span>•</span>
              <span>{formatRelativeTime(job.created_at)}</span>
            </div>
          </div>
        </div>

        {/* Status and Action Buttons */}
        <div className="flex items-center gap-2.5">
          {/* Connection Status Pill */}
          <div
            className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium border ${
              connectionStatus === "connected"
                ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                : connectionStatus === "reconnecting"
                ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                : connectionStatus === "polling"
                ? "bg-blue-500/10 text-blue-400 border-blue-500/20"
                : "bg-slate-800 text-slate-400 border-slate-700"
            }`}
          >
            <Radio
              className={`h-3 w-3 ${
                connectionStatus === "connected"
                  ? "animate-pulse text-emerald-400"
                  : ""
              }`}
            />
            <span className="capitalize">{connectionStatus}</span>
          </div>

          {!isTerminal && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => cancelMutation.mutate(job.id)}
              isLoading={cancelMutation.isPending}
              className="text-red-400 border-red-500/30 hover:bg-red-500/10 hover:text-red-300"
            >
              <XCircle className="mr-1.5 h-3.5 w-3.5" />
              Cancel Job
            </Button>
          )}

          {activeStatus === "FAILED" && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => retryMutation.mutate(job.id)}
              isLoading={retryMutation.isPending}
              className="gap-1.5"
            >
              <RotateCw className="h-3.5 w-3.5" />
              Retry Job
            </Button>
          )}
        </div>
      </div>

      {/* Main Processing Timeline Card */}
      <Card className="bg-[#0E111A] border-[#1A1F2E] overflow-hidden">
        <CardHeader className="border-b border-[#1A1F2E] pb-4">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-sm font-semibold text-white">Autonomous Pipeline Telemetry</CardTitle>
              <p className="text-xs text-[#94A3B8] mt-0.5">
                {activeStatus === "PENDING" || activeStatus === "QUEUED"
                  ? "Job Pending in Queue — Waiting for available worker..."
                  : (activeStage || "Processing audio & video filters")}
              </p>
            </div>
            <div className="text-right">
              <span className="text-sm font-bold text-red-400">
                {Math.round(activeProgress * 100)}%
              </span>
              <p className="text-[10px] text-[#64748B]">Active Stage</p>
            </div>
          </div>
          <div className="mt-3">
            <Progress value={Math.round(activeProgress * 100)} />
          </div>
        </CardHeader>

        <CardContent className="pt-6">
          {(activeStatus === "PENDING" || activeStatus === "QUEUED") && (
            <div className="flex items-center gap-3 p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-300 text-xs mb-4">
              <div className="w-2.5 h-2.5 rounded-full bg-amber-400 animate-ping" />
              <span className="font-medium">
                Job is Pending in Queue — Waiting for an available worker in the pool (First-Come, First-Served)
              </span>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            {PIPELINE_STAGES.map((stage, idx) => {
              const isPast = currentStageIndex > idx;
              const isCurrent = currentStageIndex === idx;
              const isPending = currentStageIndex < idx;
              const isFailedStage = activeStatus === "FAILED" && currentStageIndex === idx;

              return (
                <div
                  key={stage.key}
                  className={`rounded-xl border p-3.5 transition-all ${
                    isCurrent
                      ? "border-red-500/50 bg-red-500/10 shadow-lg shadow-red-950/20"
                      : isPast
                      ? "border-emerald-500/20 bg-emerald-500/5"
                      : isFailedStage
                      ? "border-red-500/40 bg-red-500/10"
                      : "border-[#1A1F2E] bg-[#121520]/40 opacity-60"
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-mono font-semibold text-[#64748B]">
                      0{idx + 1}
                    </span>
                    {isPast && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                    {isCurrent && <Loader2 className="h-4 w-4 animate-spin text-red-400" />}
                    {isFailedStage && <AlertTriangle className="h-4 w-4 text-red-400" />}
                    {isPending && <Clock className="h-4 w-4 text-[#475569]" />}
                  </div>
                  <h4 className="text-xs font-semibold text-white">{stage.label}</h4>
                  <p className="text-[10px] text-[#94A3B8] mt-1 leading-snug">{stage.desc}</p>

                  {stage.key === "DOWNLOADING" && isCurrent && downloadProgress && (
                    <div className="mt-2.5 pt-2 border-t border-red-500/20 space-y-1.5">
                      <div className="flex items-center justify-between text-[10px]">
                        <span className="font-semibold text-red-300">
                          {downloadProgress.stream_type === "audio" ? "Audio Track" : "Video Stream"} ({downloadProgress.percent}%)
                        </span>
                        <span className="text-slate-400 font-mono text-[9px]">
                          {downloadProgress.downloaded_mb ?? 0}MB / {downloadProgress.total_mb ?? 0}MB
                        </span>
                      </div>
                      <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-gradient-to-r from-red-600 to-red-500 transition-all duration-300 rounded-full"
                          style={{ width: `${Math.min(100, Math.max(0, downloadProgress.percent))}%` }}
                        />
                      </div>
                      <div className="flex justify-between items-center text-[9px] text-slate-400">
                        <span>{downloadProgress.speed || "Streaming..."}</span>
                        <span>ETA: {downloadProgress.eta || "calculating..."}</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {activeErrorMessage && (
            <div className="mt-6 rounded-xl border border-red-500/30 bg-red-500/10 p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
                <div>
                  <h5 className="text-xs font-semibold text-red-300">Pipeline Failure Detected</h5>
                  <p className="text-xs text-red-400/90 mt-1 leading-relaxed">
                    {activeErrorMessage}
                  </p>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Generated Clips Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-white flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-red-400" />
              <span>Extracted Viral Clips</span>
            </h3>
            <p className="text-xs text-[#94A3B8]">
              {isCompleted
                ? `Ready for export: ${results?.rendered_clips?.length || 0} vertical clips with animated subtitles`
                : isRendering && results?.rendered_clips && results.rendered_clips.length > 0
                ? `Rendering in progress: ${results.rendered_clips.length} clip${results.rendered_clips.length > 1 ? "s" : ""} rendered so far — live streaming to feed`
                : "Clips will appear here automatically as each finishes rendering"}
            </p>
          </div>
        </div>

        {results?.rendered_clips && results.rendered_clips.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {results.rendered_clips.map((clip, index) => {
              const candidate = results.candidates?.find((c) => c.clip_id === clip.clip_id);
              const score = clip.virality_score || candidate?.virality_score || 85;
              const hook = clip.hook || candidate?.hook || "Engaging key moment";
              const povEn = clip.pov_en || candidate?.pov_en;
              const povHi = clip.pov_hi || candidate?.pov_hi;
              const summary = clip.summary || candidate?.summary || "";
              const category = candidate?.category || "Highlight";
              const duration = clip.duration || candidate?.duration || 30;

              const thumbUrl = jobsApi.getClipThumbnailUrl(job.id, clip.clip_id);
              const videoUrl = jobsApi.getClipVideoUrl(job.id, clip.clip_id);

              return (
                <div
                  key={clip.clip_id}
                  className="group relative flex flex-col overflow-hidden rounded-2xl border border-[#1A1F2E] bg-[#0E111A] hover:border-red-500/50 transition-all duration-200 shadow-lg"
                >
                  {/* Thumbnail / Video Preview Box (9:16 Aspect ratio container) */}
                  <div
                    onClick={() => setSelectedClip(clip)}
                    className="relative aspect-[9/16] w-full max-h-[380px] bg-black overflow-hidden cursor-pointer"
                  >
                    <img
                      src={thumbUrl}
                      alt={hook}
                      className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-300"
                      onError={(e) => {
                        (e.target as HTMLElement).style.display = "none";
                      }}
                    />

                    {/* Gradient Overlay */}
                    <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/20 to-transparent" />

                    {/* Play Button Overlay */}
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="h-12 w-12 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-xl group-hover:scale-110 group-hover:bg-red-500 transition-all duration-200">
                        <Play className="h-5 w-5 fill-current ml-0.5" />
                      </div>
                    </div>

                    {/* Top Badges */}
                    <div className="absolute top-3 left-3 right-3 flex items-center justify-between">
                      <span className="rounded-full bg-black/60 backdrop-blur-md px-2.5 py-1 text-[10px] font-semibold text-white border border-white/10">
                        {category}
                      </span>
                      <span className="rounded-full bg-red-600/90 backdrop-blur-md px-2.5 py-1 text-[10px] font-bold text-white shadow">
                        Virality: {score}/100
                      </span>
                    </div>

                    {/* Duration Badge */}
                    <div className="absolute bottom-3 right-3 rounded bg-black/70 px-2 py-0.5 text-[10px] font-mono text-white">
                      {formatDuration(duration)}
                    </div>
                  </div>

                  {/* Card Content */}
                  <div className="flex-1 p-4 flex flex-col justify-between">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <h4 className="text-xs font-semibold text-white line-clamp-2 leading-snug">
                          &ldquo;{hook}&rdquo;
                        </h4>
                        <button
                          onClick={() => handleCopyHook(hook)}
                          title="Copy Hook"
                          className="text-[#64748B] hover:text-white transition-colors p-1"
                        >
                          {copiedHook === hook ? (
                            <Check className="h-3.5 w-3.5 text-emerald-400" />
                          ) : (
                            <Copy className="h-3.5 w-3.5" />
                          )}
                        </button>
                      </div>

                      {(povEn || povHi) && (
                        <div className="mt-2.5 rounded-lg border border-red-500/20 bg-red-500/10 p-2 space-y-1">
                          {povEn && (
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="font-semibold text-red-300">
                                POV (EN): &ldquo;{povEn}&rdquo;
                              </span>
                              <button
                                onClick={() => handleCopyHook(povEn)}
                                className="text-[#64748B] hover:text-white p-0.5"
                                title="Copy English POV"
                              >
                                <Copy className="h-3 w-3" />
                              </button>
                            </div>
                          )}
                          {povHi && (
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="font-semibold text-amber-300">
                                POV (HI): &ldquo;{povHi}&rdquo;
                              </span>
                              <button
                                onClick={() => handleCopyHook(povHi)}
                                className="text-[#64748B] hover:text-white p-0.5"
                                title="Copy Hindi POV"
                              >
                                <Copy className="h-3 w-3" />
                              </button>
                            </div>
                          )}
                        </div>
                      )}

                      {summary && (
                        <p className="mt-1.5 text-[11px] text-[#94A3B8] line-clamp-2 leading-relaxed">
                          {summary}
                        </p>
                      )}
                    </div>

                    {/* Actions */}
                    <div className="mt-4 pt-3 border-t border-[#1E2638] flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setSelectedClip(clip)}
                        className="flex-1 text-xs gap-1.5"
                      >
                        <Play className="h-3.5 w-3.5" />
                        Preview
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => downloadClipFile(videoUrl, `${clip.clip_id}.mp4`)}
                        className="gap-1.5 text-xs bg-red-600 hover:bg-red-500 text-white cursor-pointer"
                      >
                        <Download className="h-3.5 w-3.5" />
                        MP4
                      </Button>
                    </div>
                  </div>
                </div>
              );
            })}

            {/* Live Streaming Placeholder Card for the Next Clip being rendered */}
            {!isCompleted && isRendering && (
              <div className="group relative flex flex-col items-center justify-center rounded-2xl border border-dashed border-red-500/40 bg-red-500/5 p-6 text-center aspect-[9/16] max-h-[380px] shadow-lg">
                <div className="h-12 w-12 rounded-full bg-red-600/20 flex items-center justify-center mb-3">
                  <Loader2 className="h-6 w-6 animate-spin text-red-400" />
                </div>
                <h4 className="text-sm font-semibold text-white">Rendering Next Clip</h4>
                <p className="text-xs text-[#94A3B8] mt-1 max-w-[200px] leading-relaxed">
                  Reframing to 9:16 vertical & burning animated subtitles...
                </p>
                <span className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-red-500/10 px-2.5 py-0.5 text-[10px] font-medium text-red-300 border border-red-500/20">
                  <span className="h-1.5 w-1.5 rounded-full bg-red-400 animate-ping" />
                  Live Rendering
                </span>
              </div>
            )}
          </div>
        ) : isCompleted && isLoadingResults ? (
          <div className="rounded-2xl border border-red-500/20 bg-red-500/5 p-12 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-red-400 mb-3" />
            <h4 className="text-sm font-semibold text-white">Loading Rendered Clips</h4>
            <p className="text-xs text-[#94A3B8] mt-1">
              Synchronizing video renders, thumbnails, and viral copy...
            </p>
          </div>
        ) : isCompleted ? (
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-8 text-center text-xs text-[#94A3B8]">
            No clips were generated for this video.
          </div>
        ) : (
          <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/40 p-12 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-red-400 mb-3" />
            <h4 className="text-sm font-semibold text-white">Pipeline in Progress</h4>
            <p className="text-xs text-[#94A3B8] mt-1 max-w-sm mx-auto">
              Julius is processing speech timestamps and rendering 9:16 vertical videos. Finished clips will appear here one by one as they complete.
            </p>
          </div>
        )}
      </div>

      {/* Video Player Modal Dialog */}
      {selectedClip && (
        <Dialog
          open={Boolean(selectedClip)}
          onOpenChange={() => {
            setSelectedClip(null);
            setVideoLoadError(false);
            setModalBlobUrl(null);
            setIsModalBuffering(true);
            setBufferPercent(0);
          }}
        >
          <DialogHeader>
            <DialogTitle className="text-sm truncate pr-8">
              {selectedClip.hook || `Clip ${selectedClip.clip_id}`}
            </DialogTitle>
          </DialogHeader>

          <div className="flex flex-col items-center w-full">
            <div className="relative aspect-[9/16] h-[60vh] max-h-[500px] w-auto max-w-full rounded-xl overflow-hidden bg-black shadow-2xl border border-[#263147] flex items-center justify-center">
              <SafeVideoPlayer
                key={selectedClip.clip_id}
                src={jobsApi.getClipVideoUrl(job.id, selectedClip.clip_id)}
                controls
                autoPlay
                playsInline
                preload="metadata"
                className="h-full w-full object-contain"
                onBlobReady={(url) => {
                  setModalBlobUrl(url);
                  setIsModalBuffering(false);
                  setBufferPercent(100);
                  setVideoLoadError(false);
                }}
                onLoadingChange={(loading) => setIsModalBuffering(loading)}
                onProgress={(pct) => setBufferPercent(pct)}
                onError={() => {
                  setVideoLoadError(true);
                  setIsModalBuffering(false);
                }}
              />
            </div>

            {videoLoadError && (
              <div className="w-full mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-center text-xs text-amber-300">
                Browser preview could not be loaded. You can still download the MP4 directly.
              </div>
            )}

            <div className="w-full mt-3 flex items-center justify-between gap-3 text-xs">
              <span className="text-[#94A3B8] text-[11px] sm:text-xs truncate">
                Format: 1080×1920 (9:16) • H.264 / AAC
              </span>
              <Button
                size="sm"
                disabled={isModalBuffering && !videoLoadError}
                onClick={() => {
                  const targetUrl = modalBlobUrl || jobsApi.getClipVideoUrl(job.id, selectedClip.clip_id, true);
                  downloadClipFile(targetUrl, `${selectedClip.clip_id}.mp4`);
                }}
                className={`relative overflow-hidden gap-1.5 shrink-0 transition-all font-semibold ${
                  isModalBuffering && !videoLoadError
                    ? "bg-[#161B26] text-[#64748B] border border-[#232B3E] cursor-not-allowed opacity-90"
                    : "bg-red-600 hover:bg-red-500 text-white cursor-pointer shadow-lg shadow-red-950/40"
                }`}
              >
                {/* Live buffer progress bar background inside button */}
                {isModalBuffering && !videoLoadError && bufferPercent > 0 && (
                  <div
                    className="absolute inset-0 bg-red-600/25 transition-all duration-150 pointer-events-none"
                    style={{ width: `${bufferPercent}%` }}
                  />
                )}

                {isModalBuffering && !videoLoadError ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-red-500 z-10" />
                    <span className="z-10">
                      {bufferPercent > 0 ? `Buffering ${bufferPercent}%...` : "Buffering Clip..."}
                    </span>
                  </>
                ) : (
                  <>
                    <Download className="h-3.5 w-3.5 z-10" />
                    <span className="z-10">Download MP4</span>
                  </>
                )}
              </Button>
            </div>
          </div>
        </Dialog>
      )}
    </div>
  );
}

export default function ProjectDetailPage() {
  return (
    <React.Suspense
      fallback={
        <div className="p-8 text-center text-sm text-[#94A3B8]">
          Loading project details...
        </div>
      }
    >
      <ProjectDetailContent />
    </React.Suspense>
  );
}

