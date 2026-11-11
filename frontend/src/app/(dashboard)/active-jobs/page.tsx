"use client";

import * as React from "react";
import Link from "next/link";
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
} from "lucide-react";
import { useJobs } from "@/hooks/use-jobs";
import { Job, JobStatus } from "@/lib/api/types";
import { useJobEvents } from "@/hooks/use-job-events";
import { cn } from "@/lib/utils";

// Active Job Card with live SSE telemetry
function ActiveJobCard({
  job: initialJob,
  isInitiallyExpanded = false,
}: {
  job: Job;
  isInitiallyExpanded?: boolean;
}) {
  const [isExpanded, setIsExpanded] = React.useState(isInitiallyExpanded);

  // Connect live SSE events for this active job
  const { lastEvent } = useJobEvents({
    jobId: initialJob.id,
    initialJob,
    enabled: !["COMPLETED", "FAILED", "CANCELLED"].includes(initialJob.status),
  });

  const activeStatus = lastEvent?.status || initialJob.status;
  const currentStage = lastEvent?.current_stage || initialJob.current_stage || "Initializing...";
  const rawProgress = lastEvent?.stage_progress ?? initialJob.stage_progress ?? 0;
  const progressPercent = Math.round(rawProgress * 100);

  // Telemetry details
  const telemetry = (lastEvent?.data || {}) as Record<string, any>;
  const downloadStats = (telemetry.download || {}) as Record<string, any>;
  const transcribeStats = (telemetry.transcribe || {}) as Record<string, any>;

  // Formatted source URL
  const displayUrl = initialJob.source_url
    ? initialJob.source_url.replace("https://www.", "").replace("https://", "")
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
          label: "Downloading",
          color: "border-sky-500/30 bg-sky-500/10 text-sky-400",
          icon: Download,
          eta: downloadStats.eta_str || "~ 2 min",
        };
      case "TRANSCRIBING":
        return {
          label: "Processing",
          color: "border-red-500/40 bg-red-500/15 text-red-300",
          icon: Loader2,
          eta: "~ 4 min",
        };
      case "ANALYZING":
        return {
          label: "Analyzing",
          color: "border-purple-500/30 bg-purple-500/10 text-purple-300",
          icon: Sparkles,
          eta: "~ 1 min",
        };
      case "RENDERING":
        return {
          label: "Rendering",
          color: "border-amber-500/30 bg-amber-500/10 text-amber-300",
          icon: Scissors,
          eta: "~ 3 min",
        };
      case "COMPLETED":
        return {
          label: "Completed",
          color: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
          icon: CheckCircle2,
          eta: "Ready",
        };
      case "FAILED":
        return {
          label: "Failed",
          color: "border-red-500/30 bg-red-500/10 text-red-400",
          icon: AlertTriangle,
          eta: "Stopped",
        };
      default:
        return {
          label: "Queued",
          color: "border-[#212738] bg-[#141824] text-[#94A3B8]",
          icon: Clock,
          eta: "In queue",
        };
    }
  };

  const statusBadge = getStatusBadge();
  const StatusIcon = statusBadge.icon;

  return (
    <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] overflow-hidden transition-all duration-200 hover:border-[#283045] shadow-lg">
      {/* Main Collapsible Card Header */}
      <div className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          {/* Thumbnail & Title Info */}
          <div className="flex items-start gap-4 min-w-0 flex-1">
            {/* Thumbnail Box */}
            <div className="relative aspect-video w-32 sm:w-40 rounded-xl overflow-hidden bg-black shrink-0 border border-[#212738]">
              <img
                src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80"
                alt="Job video"
                className="h-full w-full object-cover brightness-85"
              />
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="h-7 w-7 rounded-full bg-black/60 backdrop-blur-md flex items-center justify-center text-white shadow">
                  <Play className="h-3 w-3 fill-current ml-0.5" />
                </div>
              </div>
              <div className="absolute bottom-1.5 right-1.5 rounded bg-black/80 px-1.5 py-0.2 text-[9px] font-mono text-white">
                {initialJob.duration_seconds
                  ? `${Math.floor(initialJob.duration_seconds / 60)}:${String(
                      Math.floor(initialJob.duration_seconds % 60)
                    ).padStart(2, "0")}`
                  : "1:42:08"}
              </div>
            </div>

            {/* Title & Metadata Badges */}
            <div className="min-w-0 flex-1 space-y-2">
              <h3 className="text-sm sm:text-base font-bold text-white truncate leading-snug">
                {initialJob.custom_job_id || "The Future of AI (Full Podcast)"}
              </h3>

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
                  <span>Clips: {initialJob.target_clip_count || 5}</span>
                </span>
                <span className="inline-flex items-center gap-1 rounded-full border border-[#212738] bg-[#121520] px-2.5 py-0.5 text-[11px] font-medium text-[#94A3B8]">
                  <Globe className="h-3 w-3 text-[#64748B]" />
                  <span>Video: {initialJob.video_language || "English"}</span>
                </span>
                <span className="inline-flex items-center gap-1 rounded-full border border-[#212738] bg-[#121520] px-2.5 py-0.5 text-[11px] font-medium text-[#94A3B8]">
                  <MessageSquare className="h-3 w-3 text-[#64748B]" />
                  <span>POV: {initialJob.copy_language === "hi" ? "Hindi" : initialJob.copy_language || "English"}</span>
                </span>
              </div>
            </div>
          </div>

          {/* Right Status Badge & Expand Toggle */}
          <div className="flex items-center gap-3 shrink-0 self-start sm:self-center">
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold shadow-sm",
                statusBadge.color
              )}
            >
              <StatusIcon className="h-3.5 w-3.5 animate-spin" />
              <span>{statusBadge.label}</span>
            </span>

            <span className="text-xs text-[#94A3B8] hidden sm:inline">
              ETA: {statusBadge.eta}
            </span>

            <button
              onClick={() => setIsExpanded(!isExpanded)}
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
              className="h-full bg-gradient-to-r from-red-600 to-red-500 rounded-full transition-all duration-300 shadow-[0_0_12px_rgba(239,68,68,0.5)]"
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
            <div className="flex flex-col items-center text-center p-3 rounded-xl border border-[#1A1F2E] bg-[#0E111A]">
              <div className="h-8 w-8 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center mb-2">
                <CheckCircle2 className="h-4 w-4" />
              </div>
              <span className="text-xs font-bold text-white">Pending</span>
              <span className="text-[10px] text-emerald-400 mt-0.5">Completed</span>
            </div>

            {/* 2. Downloading */}
            <div
              className={cn(
                "flex flex-col items-center text-center p-3 rounded-xl border transition-colors",
                getStageState("download") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10"
                  : getStageState("download") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center mb-2",
                  getStageState("download") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50 shadow-sm"
                    : getStageState("download") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <Download className="h-4 w-4" />
              </div>
              <span className="text-xs font-bold text-white">Downloading</span>
              <span
                className={cn(
                  "text-[10px] mt-0.5",
                  getStageState("download") === "in_progress"
                    ? "text-red-400 font-semibold"
                    : getStageState("download") === "completed"
                    ? "text-emerald-400"
                    : "text-[#64748B]"
                )}
              >
                {getStageState("download") === "in_progress"
                  ? `In Progress · ${downloadStats.percent || "18%"}`
                  : getStageState("download") === "completed"
                  ? "Completed"
                  : "Waiting"}
              </span>
            </div>

            {/* 3. Transcribing */}
            <div
              className={cn(
                "flex flex-col items-center text-center p-3 rounded-xl border transition-colors",
                getStageState("transcribe") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10 shadow-sm"
                  : getStageState("transcribe") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center mb-2",
                  getStageState("transcribe") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50 shadow-sm"
                    : getStageState("transcribe") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <FileText className="h-4 w-4" />
              </div>
              <span className="text-xs font-bold text-white">Transcribing</span>
              <span
                className={cn(
                  "text-[10px] mt-0.5",
                  getStageState("transcribe") === "in_progress"
                    ? "text-red-400 font-semibold"
                    : getStageState("transcribe") === "completed"
                    ? "Completed"
                    : "Waiting"
                )}
              >
                {getStageState("transcribe") === "in_progress"
                  ? "In Progress · 62%"
                  : getStageState("transcribe") === "completed"
                  ? "Completed"
                  : "Waiting"}
              </span>
            </div>

            {/* 4. Analyzing */}
            <div
              className={cn(
                "flex flex-col items-center text-center p-3 rounded-xl border transition-colors",
                getStageState("analyze") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10"
                  : getStageState("analyze") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center mb-2",
                  getStageState("analyze") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50"
                    : getStageState("analyze") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <Sparkles className="h-4 w-4" />
              </div>
              <span className="text-xs font-bold text-white">Analyzing</span>
              <span
                className={cn(
                  "text-[10px] mt-0.5",
                  getStageState("analyze") === "in_progress"
                    ? "text-red-400 font-semibold"
                    : getStageState("analyze") === "completed"
                    ? "Completed"
                    : "Waiting"
                )}
              >
                {getStageState("analyze") === "in_progress" ? "In Progress" : getStageState("analyze") === "completed" ? "Completed" : "Waiting"}
              </span>
            </div>

            {/* 5. Rendering */}
            <div
              className={cn(
                "flex flex-col items-center text-center p-3 rounded-xl border transition-colors",
                getStageState("render") === "in_progress"
                  ? "border-red-500/60 bg-red-500/10"
                  : getStageState("render") === "completed"
                  ? "border-emerald-500/30 bg-emerald-500/5"
                  : "border-[#1A1F2E] bg-[#0E111A]"
              )}
            >
              <div
                className={cn(
                  "h-8 w-8 rounded-full flex items-center justify-center mb-2",
                  getStageState("render") === "in_progress"
                    ? "bg-red-500/20 text-red-400 border border-red-500/50"
                    : getStageState("render") === "completed"
                    ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                    : "bg-[#161A26] text-[#64748B]"
                )}
              >
                <Scissors className="h-4 w-4" />
              </div>
              <span className="text-xs font-bold text-white">Rendering</span>
              <span
                className={cn(
                  "text-[10px] mt-0.5",
                  getStageState("render") === "in_progress"
                    ? "text-red-400 font-semibold"
                    : getStageState("render") === "completed"
                    ? "Completed"
                    : "Waiting"
                )}
              >
                {getStageState("render") === "in_progress" ? "In Progress" : getStageState("render") === "completed" ? "Completed" : "Waiting"}
              </span>
            </div>
          </div>

          {/* Telemetry Detail Stats Card */}
          <div className="rounded-xl border border-[#1A1F2E] bg-[#0E111A] p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center shrink-0">
                <FileText className="h-4 w-4" />
              </div>
              <div>
                <h4 className="text-xs font-bold text-white">{currentStage}</h4>
                <p className="text-[11px] text-[#64748B]">
                  Word-level timestamps & speech recognition inference
                </p>
              </div>
            </div>

            {/* Metrics Grid */}
            <div className="flex items-center gap-6 text-xs text-[#94A3B8]">
              <div>
                <span className="text-[10px] text-[#64748B] block">Duration</span>
                <span className="font-semibold text-white">1:42:08</span>
              </div>
              <div>
                <span className="text-[10px] text-[#64748B] block">Words (so far)</span>
                <span className="font-semibold text-white">
                  {transcribeStats.word_count?.toLocaleString() || "48,392"}
                </span>
              </div>
              <div>
                <span className="text-[10px] text-[#64748B] block">Segments</span>
                <span className="font-semibold text-white">
                  {transcribeStats.segment_count?.toLocaleString() || "4,120"}
                </span>
              </div>
              <div>
                <span className="text-[10px] text-[#64748B] block">Speed</span>
                <span className="font-semibold text-emerald-400">2.8x</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ActiveJobsPage() {
  const { data: jobList, refetch, isRefetching } = useJobs({ limit: 50 });
  const [activeTab, setActiveTab] = React.useState<"all" | "processing" | "queued" | "completed" | "failed">("all");

  const jobs = (jobList?.items || jobList?.jobs || []) as Job[];

  // Filter jobs by tab
  const activeJobs = React.useMemo(() => {
    return jobs.filter((j) => {
      if (activeTab === "all") return true;
      if (activeTab === "processing") return ["DOWNLOADING", "TRANSCRIBING", "ANALYZING", "RENDERING"].includes(j.status);
      if (activeTab === "queued") return j.status === "PENDING";
      if (activeTab === "completed") return j.status === "COMPLETED";
      if (activeTab === "failed") return j.status === "FAILED";
      return true;
    });
  }, [jobs, activeTab]);

  const countByTab = {
    all: jobs.length,
    processing: jobs.filter((j) => ["DOWNLOADING", "TRANSCRIBING", "ANALYZING", "RENDERING"].includes(j.status)).length,
    queued: jobs.filter((j) => j.status === "PENDING").length,
    completed: jobs.filter((j) => j.status === "COMPLETED").length,
    failed: jobs.filter((j) => j.status === "FAILED").length,
  };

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
            Track your running jobs in real-time. See live progress for each stage from download to rendering.
          </p>
        </div>

        <button
          onClick={() => refetch()}
          disabled={isRefetching}
          className="flex items-center gap-2 rounded-xl border border-[#212738] bg-[#0E111A] px-3.5 py-2 text-xs font-semibold text-white hover:border-red-500/40 hover:bg-[#121520] transition-colors cursor-pointer"
        >
          <RotateCw className={cn("h-3.5 w-3.5", isRefetching && "animate-spin text-red-400")} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Status Filter Tabs */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1 select-none">
        <button
          onClick={() => setActiveTab("all")}
          className={cn(
            "rounded-xl border px-4 py-2 text-xs font-semibold transition-all cursor-pointer",
            activeTab === "all"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          All ({countByTab.all || 2})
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
          Processing ({countByTab.processing || 2})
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
          <Layers className="h-3.5 w-3.5" />
          Queued ({countByTab.queued})
        </button>

        <button
          onClick={() => setActiveTab("completed")}
          className={cn(
            "rounded-xl border px-4 py-2 text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5",
            activeTab === "completed"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          Completed ({countByTab.completed})
        </button>
      </div>

      {/* Jobs List */}
      <div className="space-y-4">
        {activeJobs.length > 0 ? (
          activeJobs.map((job, idx) => (
            <ActiveJobCard
              key={job.id}
              job={job}
              isInitiallyExpanded={idx === 0}
            />
          ))
        ) : (
          <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-12 text-center space-y-3">
            <Activity className="mx-auto h-8 w-8 text-[#64748B]" />
            <h4 className="text-sm font-semibold text-white">No active jobs</h4>
            <p className="text-xs text-[#94A3B8] max-w-sm mx-auto">
              You don&apos;t have any jobs running right now. Ingest a video to start extracting viral clips.
            </p>
            <Link
              href="/create-job"
              className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-xs font-bold text-white hover:bg-red-500 transition-colors"
            >
              + Create New Job
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
