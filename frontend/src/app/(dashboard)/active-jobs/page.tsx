"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  RotateCw,
  Play,
  ChevronDown,
  ChevronUp,
  Download,
  FileText,
  Sparkles,
  Scissors,
  CheckCircle2,
  Clock,
  Layers,
  Globe,
  MessageSquare,
  AlertTriangle,
  Loader2,
  ExternalLink,
  Film,
  FolderOpen,
  Smartphone,
  Check,
  FileVideo,
  History,
  XCircle,
} from "lucide-react";
import { useJobs, useJobResults } from "@/hooks/use-jobs";
import { Job, JobStatus, RenderedClip } from "@/lib/api/types";
import { useJobEvents } from "@/hooks/use-job-events";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";
import { Dialog, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { SafeVideoPlayer } from "@/components/ui/safe-video-player";
import { cn, formatDuration, getJobDisplayTitle, getJobThumbnail, downloadClipFile } from "@/lib/utils";

// Active Job Card with live SSE telemetry and post-render clip preview
function ActiveJobCard({
  job: initialJob,
  isInitiallyExpanded = false,
  onOpenClipModal,
  onJobCancelled,
}: {
  job: Job;
  isInitiallyExpanded?: boolean;
  onOpenClipModal: (clip: RenderedClip, job: Job) => void;
  onJobCancelled?: (jobId: string) => void;
}) {
  const router = useRouter();
  const [isExpanded, setIsExpanded] = React.useState(isInitiallyExpanded);
  const [isDownloadingAll, setIsDownloadingAll] = React.useState(false);
  const [isCancelling, setIsCancelling] = React.useState(false);

  // Connect live SSE events for active running jobs
  const { lastEvent } = useJobEvents({
    jobId: initialJob.id,
    initialJob,
    enabled: !["COMPLETED", "FAILED", "CANCELLED"].includes(initialJob.status),
  });

  // Monotonic pipeline ordering guard to prevent late/stale events from regressing status
  const STATUS_ORDER: Record<string, number> = {
    PENDING: 0,
    QUEUED: 0,
    DOWNLOADING: 1,
    PREPARING_AUDIO: 1,
    TRANSCRIBING: 2,
    ANALYZING: 3,
    RENDERING: 4,
    COMPLETED: 5,
    FAILED: 6,
    CANCELLED: 6,
  };

  const initialRank = STATUS_ORDER[initialJob.status] ?? 0;
  const eventRank = lastEvent?.status ? (STATUS_ORDER[lastEvent.status] ?? -1) : -1;
  const useEvent = Boolean(lastEvent) && eventRank >= initialRank;

  const activeStatus = (useEvent ? (lastEvent?.status || initialJob.status) : initialJob.status) as JobStatus;
  const rawProgress = useEvent ? (lastEvent?.stage_progress ?? initialJob.stage_progress ?? 0) : (initialJob.stage_progress ?? 0);
  const progressPercent = activeStatus === "COMPLETED" ? 100 : Math.round(rawProgress * 100);

  // Telemetry details
  const telemetry = (lastEvent?.data || {}) as Record<string, any>;
  const downloadStats = (telemetry.download || {}) as Record<string, any>;

  // Fetch rendered clips if completed or currently in rendering stage
  const shouldFetchResults = isExpanded && (activeStatus === "COMPLETED" || activeStatus === "RENDERING");
  const { data: results, isLoading: isLoadingResults } = useJobResults(
    initialJob.id,
    shouldFetchResults
  );

  const clips = results?.rendered_clips || [];

  const displayTitle = getJobDisplayTitle(initialJob);
  const thumbnailSrc = getJobThumbnail(initialJob);
  const durationStr = formatDuration(initialJob.media_metadata?.duration);

  const displayUrl = initialJob.source_url
    ? initialJob.source_url.replace(/^https?:\/\/(www\.)?/, "")
    : "Local File Upload";

  const getStageState = (stageKey: "pending" | "download" | "transcribe" | "analyze" | "render") => {
    const status = activeStatus;
    const order = ["PENDING", "DOWNLOADING", "TRANSCRIBING", "ANALYZING", "RENDERING", "COMPLETED"];
    const currentIdx = order.indexOf(status);

    const stageMap: Record<string, number> = {
      pending: 0,
      download: 1,
      transcribe: 2,
      analyze: 3,
      render: 4,
    };

    const targetIdx = stageMap[stageKey];
    if (currentIdx > targetIdx || status === "COMPLETED") return "completed";
    if (currentIdx === targetIdx) return "in_progress";
    return "waiting";
  };

  const getStatusBadge = () => {
    switch (activeStatus) {
      case "DOWNLOADING":
        return {
          label: "Getting Video",
          color: "border-sky-500/30 bg-sky-500/10 text-sky-400",
          icon: Download,
        };
      case "TRANSCRIBING":
        return {
          label: "Reading Video",
          color: "border-red-500/40 bg-red-500/15 text-red-300",
          icon: FileText,
        };
      case "ANALYZING":
        return {
          label: "Analysing Best Moments",
          color: "border-purple-500/30 bg-purple-500/10 text-purple-300",
          icon: Sparkles,
        };
      case "RENDERING":
        return {
          label: "Rendering Clips",
          color: "border-amber-500/30 bg-amber-500/10 text-amber-300",
          icon: Scissors,
        };
      case "COMPLETED":
        return {
          label: "Completed",
          color: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
          icon: CheckCircle2,
        };
      case "FAILED":
        return {
          label: "Failed",
          color: "border-red-500/30 bg-red-500/10 text-red-400",
          icon: AlertTriangle,
        };
      default:
        return {
          label: "Pending",
          color: "border-[#212738] bg-[#141824] text-[#94A3B8]",
          icon: Clock,
        };
    }
  };

  const statusBadge = getStatusBadge();
  const StatusIcon = statusBadge.icon;

  const handleDownloadAll = async () => {
    if (clips.length === 0) return;
    setIsDownloadingAll(true);
    toast.info("Downloading clips...", `Starting batch download of ${clips.length} MP4 files`);
    try {
      for (const clip of clips) {
        await downloadClipFile(
          jobsApi.getClipVideoUrl(initialJob.id, clip.clip_id, true),
          `${clip.clip_id}.mp4`
        );
        await new Promise((r) => setTimeout(r, 400));
      }
      toast.success("Download Complete", `Saved ${clips.length} clips to downloads`);
    } catch (err: any) {
      toast.error("Download Failed", err.message);
    } finally {
      setIsDownloadingAll(false);
    }
  };

  const handleCancelJob = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm(`Are you sure you want to cancel and dismiss "${displayTitle}"?`)) {
      return;
    }
    setIsCancelling(true);
    try {
      await jobsApi.cancelJob(initialJob.id);
      toast.success("Job Cancelled", `Stopped pipeline for ${displayTitle}`);
      onJobCancelled?.(initialJob.id);
    } catch (err: any) {
      toast.error("Cancellation Failed", err.message || "Failed to cancel job.");
    } finally {
      setIsCancelling(false);
    }
  };

  return (
    <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] overflow-hidden transition-all duration-200 hover:border-[#283045] shadow-lg">
      {/* Main Collapsible Card Header */}
      <div className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          {/* Thumbnail & Title Info */}
          <div className="flex items-start gap-4 min-w-0 flex-1">
            {/* Thumbnail Box */}
            <div className="relative aspect-video w-32 sm:w-40 rounded-xl overflow-hidden bg-black shrink-0 border border-[#212738]">
              {thumbnailSrc ? (
                <img
                  src={thumbnailSrc}
                  alt={displayTitle}
                  className="h-full w-full object-cover brightness-90"
                  onError={(e) => {
                    (e.target as HTMLElement).style.display = "none";
                  }}
                />
              ) : (
                <div className="h-full w-full flex items-center justify-center bg-[#121520] text-[#64748B]">
                  <FileVideo className="h-6 w-6" />
                </div>
              )}
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="h-7 w-7 rounded-full bg-black/60 backdrop-blur-md flex items-center justify-center text-white shadow">
                  <Play className="h-3 w-3 fill-current ml-0.5" />
                </div>
              </div>
              {durationStr && durationStr !== "0:00" && (
                <div className="absolute bottom-1.5 right-1.5 rounded bg-black/85 px-1.5 py-0.5 text-[9px] font-mono text-white">
                  {durationStr}
                </div>
              )}
            </div>

            {/* Title & Metadata Badges */}
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex items-center gap-2">
                <h3 className="text-sm sm:text-base font-bold text-white truncate leading-snug" title={displayTitle}>
                  {displayTitle}
                </h3>
                <Link
                  href={`/projects/${initialJob.id}`}
                  className="text-[#64748B] hover:text-red-400 transition-colors"
                  title="Open dedicated project view"
                >
                  <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                </Link>
              </div>

              {/* Source Link */}
              <div className="flex items-center gap-1.5 text-xs text-[#64748B] hover:text-[#94A3B8] transition-colors truncate">
                <span className="truncate">{displayUrl}</span>
                {initialJob.source_url && (
                  <a
                    href={initialJob.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="shrink-0 p-0.5"
                  >
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>

              {/* Badges Row */}
              <div className="flex flex-wrap items-center gap-2 pt-0.5">
                <span className="inline-flex items-center gap-1 rounded-full border border-[#212738] bg-[#121520] px-2.5 py-0.5 text-[11px] font-medium text-[#94A3B8]">
                  <Layers className="h-3 w-3 text-[#64748B]" />
                  <span>Target: {initialJob.target_clip_count || 5} clips</span>
                </span>
                <span className="inline-flex items-center gap-1 rounded-full border border-[#212738] bg-[#121520] px-2.5 py-0.5 text-[11px] font-medium text-[#94A3B8] capitalize">
                  <Globe className="h-3 w-3 text-[#64748B]" />
                  <span>Video: {initialJob.video_language || "English"}</span>
                </span>
                <span className="inline-flex items-center gap-1 rounded-full border border-[#212738] bg-[#121520] px-2.5 py-0.5 text-[11px] font-medium text-[#94A3B8]">
                  <MessageSquare className="h-3 w-3 text-[#64748B]" />
                  <span>POV: {initialJob.copy_language === "hi" ? "Hindi" : "English"}</span>
                </span>
              </div>
            </div>
          </div>

          {/* Right Status Badge & Expand Toggle */}
          <div className="flex items-center gap-3 shrink-0 self-start sm:self-center">
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold shadow-sm transition-all",
                statusBadge.color
              )}
            >
              {["DOWNLOADING", "TRANSCRIBING", "ANALYZING", "RENDERING"].includes(activeStatus) && (
                <span className="relative flex h-2 w-2 mr-0.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-current opacity-75" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-current" />
                </span>
              )}
              <StatusIcon className="h-3.5 w-3.5" />
              <span>{statusBadge.label}</span>
            </span>

            {/* Cancel / Dismiss Button */}
            {!["COMPLETED", "FAILED", "CANCELLED"].includes(activeStatus) && (
              <button
                type="button"
                onClick={handleCancelJob}
                disabled={isCancelling}
                className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/30 bg-red-500/10 hover:bg-red-500/20 text-red-400 px-2.5 py-1.5 text-xs font-semibold transition-all cursor-pointer disabled:opacity-50"
                title="Cancel and dismiss this job"
              >
                {isCancelling ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <XCircle className="h-3.5 w-3.5" />
                )}
                <span className="hidden sm:inline">Cancel</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setIsExpanded(!isExpanded)}
              aria-label={isExpanded ? "Collapse job details" : "Expand job details"}
              className="rounded-lg border border-[#212738] bg-[#121520] p-1.5 text-[#94A3B8] hover:text-white transition-colors cursor-pointer"
            >
              {isExpanded ? (
                <ChevronUp className="h-4 w-4" />
              ) : (
                <ChevronDown className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {/* Global Progress Bar */}
        <div className="flex items-center gap-4">
          <div className="h-2 flex-1 rounded-full bg-[#1A1F2E] overflow-hidden">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-300",
                activeStatus === "COMPLETED"
                  ? "bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.5)]"
                  : activeStatus === "FAILED"
                  ? "bg-red-500 shadow-[0_0_12px_rgba(239,68,68,0.5)]"
                  : "bg-gradient-to-r from-red-600 to-red-500 shadow-[0_0_12px_rgba(239,68,68,0.5)]"
              )}
              style={{ width: `${Math.max(5, progressPercent)}%` }}
            />
          </div>
          <span className="text-xs font-bold text-white min-w-[36px] text-right">
            {progressPercent}%
          </span>
        </div>
      </div>

      {/* Expanded Stage Stepper & Telemetry Section */}
      {isExpanded && (
        <div className="border-t border-[#161A26] bg-[#0A0C13] p-5 sm:p-6 space-y-6">
          {/* Horizontal 5-Stage Stepper Flow */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {/* 1. Pending */}
            <div
              className={cn(
                "flex flex-col items-center justify-between text-center p-3.5 rounded-xl border transition-all duration-150 min-h-[115px]",
                getStageState("pending") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10 shadow-sm shadow-red-950/20"
                  : getStageState("pending") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div className="flex items-center justify-between w-full text-[9px] font-mono text-[#64748B]">
                <span>01</span>
                {getStageState("pending") === "completed" && (
                  <span className="text-emerald-400 font-bold">✓</span>
                )}
              </div>
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center my-1.5",
                  getStageState("pending") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50"
                    : getStageState("pending") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                {getStageState("pending") === "completed" ? (
                  <CheckCircle2 className="h-4 w-4" />
                ) : (
                  <Clock className="h-4 w-4" />
                )}
              </div>
              <div className="space-y-0.5">
                <span className="text-xs font-bold text-white block">Pending</span>
                <span
                  className={cn(
                    "text-[10px] block font-medium",
                    getStageState("pending") === "in_progress"
                      ? "text-red-400 font-semibold"
                      : getStageState("pending") === "completed"
                      ? "text-emerald-400"
                      : "text-[#64748B]"
                  )}
                >
                  {getStageState("pending") === "completed" ? "Completed" : "Queued"}
                </span>
              </div>
            </div>

            {/* 2. Getting Video */}
            <div
              className={cn(
                "flex flex-col items-center justify-between text-center p-3.5 rounded-xl border transition-all duration-150 min-h-[115px]",
                getStageState("download") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10 shadow-sm shadow-red-950/20"
                  : getStageState("download") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div className="flex items-center justify-between w-full text-[9px] font-mono text-[#64748B]">
                <span>02</span>
                {getStageState("download") === "completed" && (
                  <span className="text-emerald-400 font-bold">✓</span>
                )}
              </div>
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center my-1.5",
                  getStageState("download") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50 shadow-sm"
                    : getStageState("download") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <Download className="h-4 w-4" />
              </div>
              <div className="space-y-0.5">
                <span className="text-xs font-bold text-white block">Getting Video</span>
                <span
                  className={cn(
                    "text-[10px] block font-medium",
                    getStageState("download") === "in_progress"
                      ? "text-red-400 font-semibold"
                      : getStageState("download") === "completed"
                      ? "text-emerald-400"
                      : "text-[#64748B]"
                  )}
                >
                  {getStageState("download") === "in_progress"
                    ? `In Progress${downloadStats.percent || downloadStats.stream_percent ? ` · ${downloadStats.percent || downloadStats.stream_percent}%` : ""}`
                    : getStageState("download") === "completed"
                    ? "Completed"
                    : "Waiting"}
                </span>
                {getStageState("download") === "in_progress" && downloadStats.speed_str && (
                  <span className="text-[9px] text-[#94A3B8] block">
                    {downloadStats.speed_str}
                  </span>
                )}
              </div>
            </div>

            {/* 3. Reading Video */}
            <div
              className={cn(
                "flex flex-col items-center justify-between text-center p-3.5 rounded-xl border transition-all duration-150 min-h-[115px]",
                getStageState("transcribe") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10 shadow-sm shadow-red-950/20"
                  : getStageState("transcribe") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div className="flex items-center justify-between w-full text-[9px] font-mono text-[#64748B]">
                <span>03</span>
                {getStageState("transcribe") === "completed" && (
                  <span className="text-emerald-400 font-bold">✓</span>
                )}
              </div>
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center my-1.5",
                  getStageState("transcribe") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50 shadow-sm"
                    : getStageState("transcribe") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <FileText className="h-4 w-4" />
              </div>
              <div className="space-y-0.5">
                <span className="text-xs font-bold text-white block">Reading Video</span>
                <span
                  className={cn(
                    "text-[10px] block font-medium",
                    getStageState("transcribe") === "in_progress"
                      ? "text-red-400 font-semibold"
                      : getStageState("transcribe") === "completed"
                      ? "text-emerald-400"
                      : "text-[#64748B]"
                  )}
                >
                  {getStageState("transcribe") === "in_progress"
                    ? "In Progress"
                    : getStageState("transcribe") === "completed"
                    ? "Completed"
                    : "Waiting"}
                </span>
              </div>
            </div>

            {/* 4. Analysing Best Moments */}
            <div
              className={cn(
                "flex flex-col items-center justify-between text-center p-3.5 rounded-xl border transition-all duration-150 min-h-[115px]",
                getStageState("analyze") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10 shadow-sm shadow-red-950/20"
                  : getStageState("analyze") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div className="flex items-center justify-between w-full text-[9px] font-mono text-[#64748B]">
                <span>04</span>
                {getStageState("analyze") === "completed" && (
                  <span className="text-emerald-400 font-bold">✓</span>
                )}
              </div>
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center my-1.5",
                  getStageState("analyze") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50"
                    : getStageState("analyze") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <Sparkles className="h-4 w-4" />
              </div>
              <div className="space-y-0.5">
                <span className="text-xs font-bold text-white block">Analysing Best Moments</span>
                <span
                  className={cn(
                    "text-[10px] block font-medium",
                    getStageState("analyze") === "in_progress"
                      ? "text-red-400 font-semibold"
                      : getStageState("analyze") === "completed"
                      ? "text-emerald-400"
                      : "text-[#64748B]"
                  )}
                >
                  {getStageState("analyze") === "in_progress"
                    ? "In Progress"
                    : getStageState("analyze") === "completed"
                    ? "Completed"
                    : "Waiting"}
                </span>
              </div>
            </div>

            {/* 5. Rendering Clips */}
            <div
              className={cn(
                "col-span-2 sm:col-span-1 flex flex-col items-center justify-between text-center p-3.5 rounded-xl border transition-all duration-150 min-h-[115px]",
                getStageState("render") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10 shadow-sm shadow-red-950/20"
                  : getStageState("render") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div className="flex items-center justify-between w-full text-[9px] font-mono text-[#64748B]">
                <span>05</span>
                {getStageState("render") === "completed" && (
                  <span className="text-emerald-400 font-bold">✓</span>
                )}
              </div>
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center my-1.5",
                  getStageState("render") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50"
                    : getStageState("render") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <Scissors className="h-4 w-4" />
              </div>
              <div className="space-y-0.5">
                <span className="text-xs font-bold text-white block">Rendering Clips</span>
                <span
                  className={cn(
                    "text-[10px] block font-medium",
                    getStageState("render") === "in_progress"
                      ? "text-red-400 font-semibold"
                      : getStageState("render") === "completed"
                      ? "text-emerald-400"
                      : "text-[#64748B]"
                  )}
                >
                  {getStageState("render") === "in_progress"
                    ? "In Progress"
                    : getStageState("render") === "completed"
                    ? "Completed"
                    : "Waiting"}
                </span>
              </div>
            </div>
          </div>

          {/* Failure Alert Banner (Visible only on failure) */}
          {activeStatus === "FAILED" && (
            <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 flex items-start sm:items-center gap-3 text-red-300">
              <AlertTriangle className="h-5 w-5 text-red-400 shrink-0 mt-0.5 sm:mt-0" />
              <div className="text-xs">
                <p className="font-bold text-red-200">Pipeline Execution Failed</p>
                <p className="text-red-300/90 text-[11px] mt-0.5">
                  {initialJob.error_message || "An error occurred during video processing. You can try creating a new job."}
                </p>
              </div>
            </div>
          )}

          {/* Generated Clips Section (Shown when job is completed or rendering clips) */}
          {(activeStatus === "COMPLETED" || clips.length > 0) && (
            <div className="pt-2 space-y-4 border-t border-[#1E2436]">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Film className="h-4 w-4 text-red-400" />
                  <h4 className="text-sm font-bold text-white">
                    Generated Clips ({clips.length > 0 ? clips.length : initialJob.clips_count || 0})
                  </h4>
                </div>

                <div className="flex items-center gap-2">
                  {clips.length > 0 && (
                    <button
                      onClick={handleDownloadAll}
                      disabled={isDownloadingAll}
                      className="flex items-center gap-1.5 rounded-xl border border-[#212738] bg-[#121520] px-3 py-1.5 text-xs font-semibold text-white hover:border-red-500/40 hover:bg-[#181D2C] transition-colors cursor-pointer"
                    >
                      <Download className="h-3.5 w-3.5 text-red-400" />
                      <span>Download All</span>
                    </button>
                  )}
                  <Link
                    href={`/projects/${initialJob.id}`}
                    className="flex items-center gap-1.5 rounded-xl border border-[#212738] bg-[#121520] px-3 py-1.5 text-xs font-semibold text-[#94A3B8] hover:text-white hover:border-red-500/40 transition-colors"
                  >
                    <FolderOpen className="h-3.5 w-3.5" />
                    <span>Project View</span>
                  </Link>
                </div>
              </div>

              {isLoadingResults ? (
                <div className="py-8 text-center space-y-2">
                  <Loader2 className="mx-auto h-6 w-6 animate-spin text-red-500" />
                  <p className="text-xs text-[#94A3B8]">Loading rendered clips...</p>
                </div>
              ) : clips.length > 0 ? (
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
                  {clips.map((clip, idx) => {
                    const hook = clip.hook || `Clip ${idx + 1}`;
                    const povText = clip.pov_hi || clip.pov_en || hook;
                    const duration = Math.round(clip.duration || 30);

                    return (
                      <div
                        key={clip.clip_id}
                        onClick={() => onOpenClipModal(clip, initialJob)}
                        className={cn(
                          "group relative flex flex-col rounded-xl overflow-hidden border bg-[#0E111A] cursor-pointer transition-all duration-200 hover:scale-[1.02]",
                          idx === 0
                            ? "border-red-500 shadow-lg shadow-red-950/40"
                            : "border-[#1F2638] hover:border-red-500/60"
                        )}
                      >
                        {/* 9:16 Aspect ratio container */}
                        <div className="relative aspect-[9/16] w-full overflow-hidden bg-black">
                          <img
                            src={jobsApi.getClipThumbnailUrl(initialJob.id, clip.clip_id)}
                            alt={hook}
                            className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-300"
                            onError={(e) => {
                              (e.target as HTMLElement).style.display = "none";
                            }}
                          />

                          {/* Dark gradient overlay */}
                          <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/20 to-transparent" />


                          {/* Play button */}
                          <div className="absolute inset-0 flex items-center justify-center">
                            <div className="h-8 w-8 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                              <Play className="h-3.5 w-3.5 fill-current ml-0.5" />
                            </div>
                          </div>

                          {/* Duration badge */}
                          <div className="absolute bottom-2 right-2 rounded bg-black/80 px-1.5 py-0.5 text-[9px] font-mono text-white">
                            {formatDuration(duration)}
                          </div>
                        </div>

                        {/* Card Footer Info */}
                        <div className="p-2.5 space-y-1">
                          <p className="text-[11px] font-bold text-white truncate" title={hook}>
                            {String(idx + 1).padStart(2, "0")}. {hook}
                          </p>
                          <div className="flex items-center justify-between text-[10px] text-[#64748B]">
                            <span className="flex items-center gap-1 text-[#94A3B8]">
                              <Sparkles className="h-2.5 w-2.5 text-red-400" />
                              <span>Virality: {clip.virality_score || 9}/10</span>
                            </span>
                            <span className="flex items-center gap-1">
                              <Smartphone className="h-2.5 w-2.5" /> 9:16
                            </span>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="py-6 text-center text-xs text-[#94A3B8]">
                  No clips have finished rendering yet.
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function ActiveJobsPage() {
  const { data: jobList, refetch, isRefetching } = useJobs({ limit: 50 });
  const [selectedClipModal, setSelectedClipModal] = React.useState<{ clip: RenderedClip; job: Job } | null>(null);
  const [modalBlobUrl, setModalBlobUrl] = React.useState<string | null>(null);
  const [isModalBuffering, setIsModalBuffering] = React.useState<boolean>(true);
  const [bufferPercent, setBufferPercent] = React.useState<number>(0);

  const jobs = (jobList?.items || jobList?.jobs || []) as Job[];

  // Strictly filter for ACTIVE / IN-PROGRESS / QUEUED jobs only.
  // Completed, Failed, and Cancelled jobs belong in Job History (/history).
  // Also filter out any zombie jobs older than 15 minutes without active updates.
  const activeJobs = React.useMemo(() => {
    const now = Date.now();
    return jobs
      .filter((j) => {
        if (["COMPLETED", "FAILED", "CANCELLED"].includes(j.status)) return false;
        const lastTime = new Date(j.updated_at || j.created_at).getTime();
        if (!isNaN(lastTime) && now - lastTime > 15 * 60 * 1000) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        const timeA = new Date(a.created_at).getTime() || 0;
        const timeB = new Date(b.created_at).getTime() || 0;
        return timeB - timeA;
      });
  }, [jobs]);

  // Counts by active subcategory
  const countByTab = {
    all: activeJobs.length,
    processing: activeJobs.filter((j) =>
      ["DOWNLOADING", "TRANSCRIBING", "ANALYZING", "RENDERING"].includes(j.status)
    ).length,
    queued: activeJobs.filter((j) =>
      ["PENDING", "QUEUED"].includes(j.status)
    ).length,
  };

  const [activeTab, setActiveTab] = React.useState<"all" | "processing" | "queued">("all");

  // Filter jobs by active tab
  const filteredJobs = React.useMemo(() => {
    if (activeTab === "processing") {
      return activeJobs.filter((j) =>
        ["DOWNLOADING", "TRANSCRIBING", "ANALYZING", "RENDERING"].includes(j.status)
      );
    }
    if (activeTab === "queued") {
      return activeJobs.filter((j) =>
        ["PENDING", "QUEUED"].includes(j.status)
      );
    }
    return activeJobs;
  }, [activeJobs, activeTab]);

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-2.5">
            <Activity className="h-6 w-6 text-red-500" />
            <span>Active <span className="text-red-500">Jobs</span></span>
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-[#94A3B8]">
            Track your in-flight pipelines in real-time. Past runs are archived in Job History.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/history"
            className="flex items-center gap-1.5 rounded-xl border border-[#212738] bg-[#0E111A] px-3.5 py-2 text-xs font-semibold text-[#94A3B8] hover:text-white hover:border-red-500/40 transition-colors"
          >
            <History className="h-3.5 w-3.5 text-red-400" />
            <span>Job History</span>
          </Link>

          <button
            onClick={() => refetch()}
            disabled={isRefetching}
            className="flex items-center gap-2 rounded-xl border border-[#212738] bg-[#0E111A] px-3.5 py-2 text-xs font-semibold text-white hover:border-red-500/40 hover:bg-[#121520] transition-colors cursor-pointer"
          >
            <RotateCw className={cn("h-3.5 w-3.5", isRefetching && "animate-spin text-red-400")} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Status Filter Tabs (Only Active States) */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1 select-none">
        <button
          onClick={() => setActiveTab("all")}
          className={cn(
            "rounded-xl border px-4 py-2 text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5",
            activeTab === "all"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          <Activity className="h-3.5 w-3.5 text-red-500" />
          <span>All Active ({countByTab.all})</span>
        </button>

        <button
          onClick={() => setActiveTab("processing")}
          className={cn(
            "rounded-xl border px-4 py-2 text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5",
            activeTab === "processing"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span>Processing ({countByTab.processing})</span>
        </button>

        <button
          onClick={() => setActiveTab("queued")}
          className={cn(
            "rounded-xl border px-4 py-2 text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5",
            activeTab === "queued"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          <Clock className="h-3.5 w-3.5" />
          <span>Queued ({countByTab.queued})</span>
        </button>
      </div>

      {/* Jobs List */}
      <div className="space-y-4">
        {filteredJobs.length > 0 ? (
          filteredJobs.map((job, idx) => (
            <ActiveJobCard
              key={job.id}
              job={job}
              isInitiallyExpanded={idx === 0}
              onOpenClipModal={(clip, j) => setSelectedClipModal({ clip, job: j })}
              onJobCancelled={() => refetch()}
            />
          ))
        ) : (
          <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-12 text-center space-y-4">
            <div className="h-12 w-12 rounded-2xl bg-red-500/10 text-red-400 flex items-center justify-center mx-auto">
              <Activity className="h-6 w-6 text-red-500" />
            </div>
            <div>
              <h4 className="text-base font-bold text-white">
                {activeTab === "processing"
                  ? "No jobs currently processing"
                  : activeTab === "queued"
                  ? "No jobs in queue"
                  : "No active jobs in progress"}
              </h4>
              <p className="text-xs text-[#94A3B8] max-w-md mx-auto mt-1 leading-relaxed">
                All your pipelines have finished processing. You can find all past video runs in Job History and preview or download all generated clips in your Library.
              </p>
            </div>
            <div className="flex items-center justify-center gap-3 pt-2">
              <Link
                href="/create-job"
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-red-600 to-red-500 px-4 py-2.5 text-xs font-bold text-white shadow-md shadow-red-950/40 hover:brightness-110 transition-all cursor-pointer"
              >
                + Create New Job
              </Link>
              <Link
                href="/history"
                className="inline-flex items-center gap-2 rounded-xl border border-[#212738] bg-[#0E111A] px-4 py-2.5 text-xs font-semibold text-white hover:border-red-500/40 transition-colors cursor-pointer"
              >
                View Job History
              </Link>
              <Link
                href="/library"
                className="inline-flex items-center gap-2 rounded-xl border border-[#212738] bg-[#0E111A] px-4 py-2.5 text-xs font-semibold text-white hover:border-red-500/40 transition-colors cursor-pointer"
              >
                Browse Library
              </Link>
            </div>
          </div>
        )}
      </div>

      {/* Video Modal Player Dialog */}
      {selectedClipModal && (
        <Dialog
          open={Boolean(selectedClipModal)}
          onOpenChange={() => {
            setSelectedClipModal(null);
            setModalBlobUrl(null);
            setIsModalBuffering(true);
            setBufferPercent(0);
          }}
        >
          <DialogHeader>
            <DialogTitle className="text-sm truncate pr-8">
              {selectedClipModal.clip.hook || `Clip ${selectedClipModal.clip.clip_id}`}
            </DialogTitle>
          </DialogHeader>

          <div className="flex flex-col items-center w-full">
            <div className="relative aspect-[9/16] h-[60vh] max-h-[500px] w-auto max-w-full rounded-xl overflow-hidden bg-black shadow-2xl border border-red-500/40 flex items-center justify-center">
              <SafeVideoPlayer
                key={selectedClipModal.clip.clip_id}
                src={jobsApi.getClipVideoUrl(
                  selectedClipModal.job.id,
                  selectedClipModal.clip.clip_id
                )}
                controls
                autoPlay
                playsInline
                preload="metadata"
                className="h-full w-full object-contain"
                onBlobReady={(url) => {
                  setModalBlobUrl(url);
                  setIsModalBuffering(false);
                  setBufferPercent(100);
                }}
                onLoadingChange={(loading) => setIsModalBuffering(loading)}
                onProgress={(pct) => setBufferPercent(pct)}
              />
            </div>

            <div className="w-full mt-3 flex items-center justify-between gap-3 text-xs">
              <span className="text-[#94A3B8] text-[11px] sm:text-xs truncate">
                Format: 1080×1920 (9:16) • MP4
              </span>
              <Button
                size="sm"
                disabled={isModalBuffering || !modalBlobUrl}
                onClick={() => {
                  if (modalBlobUrl) {
                    downloadClipFile(modalBlobUrl, `${selectedClipModal.clip.clip_id}.mp4`);
                  }
                }}
                className={`relative overflow-hidden gap-1.5 shrink-0 transition-all font-semibold ${
                  isModalBuffering || !modalBlobUrl
                    ? "bg-[#161B26] text-[#64748B] border border-[#232B3E] cursor-not-allowed opacity-90"
                    : "bg-red-600 hover:bg-red-500 text-white cursor-pointer shadow-lg shadow-red-950/40"
                }`}
              >
                {/* Live buffer progress bar background inside button */}
                {isModalBuffering && bufferPercent > 0 && (
                  <div
                    className="absolute inset-0 bg-red-600/25 transition-all duration-150 pointer-events-none"
                    style={{ width: `${bufferPercent}%` }}
                  />
                )}

                {isModalBuffering || !modalBlobUrl ? (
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
