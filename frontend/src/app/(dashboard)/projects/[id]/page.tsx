"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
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
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { formatDuration, formatRelativeTime } from "@/lib/utils";
import { ClipCandidate, JobStatus, RenderedClip } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";

const STAGES = [
  { key: "DOWNLOADING", label: "Media Ingest", desc: "Download & probe source container" },
  { key: "PREPARING_AUDIO", label: "Audio Normalization", desc: "16kHz mono & EBU R128 loudness" },
  { key: "TRANSCRIBING", label: "Whisper Turbo", desc: "Word-level timestamp alignments" },
  { key: "ANALYZING", label: "Gemini Analysis", desc: "Hook scoring & boundary refinement" },
  { key: "RENDERING", label: "Vertical Video Render", desc: "ASS karaoke subtitles & 9:16 layout" },
];

export default function ProjectDetailPage() {
  const params = useParams();
  const router = useRouter();
  const jobId = Array.isArray(params?.id) ? params.id[0] : (params?.id as string);

  const { data: job, isLoading, refetch } = useJob(jobId);
  const { data: results, isLoading: isLoadingResults } = useJobResults(
    jobId,
    job?.status === "COMPLETED"
  );

  const { connectionStatus, reconnect } = useJobEvents({
    jobId,
    initialJob: job,
    enabled: Boolean(jobId),
  });

  const cancelMutation = useCancelJob();
  const retryMutation = useRetryJob();

  // Modal Video Player State
  const [selectedClip, setSelectedClip] = React.useState<RenderedClip | null>(null);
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

  const getStageIndex = (status?: JobStatus, currentStage?: string | null): number => {
    if (!status) return 0;
    if (status === "COMPLETED") return 5;
    if (status === "FAILED" || status === "CANCELLED") return -1;
    if (status === "DOWNLOADING") return 0;
    if (status === "PREPARING_AUDIO") return 1;
    if (status === "TRANSCRIBING") return 2;
    if (status === "ANALYZING") return 3;
    if (status === "RENDERING") return 4;
    return 0;
  };

  const currentStageIndex = getStageIndex(job?.status, job?.current_stage);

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

  const isTerminal = job.status === "COMPLETED" || job.status === "FAILED" || job.status === "CANCELLED";
  const sourceTitle =
    job.source_url ||
    job.local_source_path?.split(/[\\/]/).pop() ||
    `Video Job ${job.id.substring(0, 8)}`;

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

          {job.status === "FAILED" && (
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
      <Card className="bg-[#0F131D] border-[#1E2638] overflow-hidden">
        <CardHeader className="border-b border-[#1E2638] pb-4">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-sm font-semibold">Autonomous Pipeline Telemetry</CardTitle>
              <p className="text-xs text-[#94A3B8] mt-0.5">
                {job.current_stage || "Processing audio & video filters"}
              </p>
            </div>
            <div className="text-right">
              <span className="text-sm font-bold text-indigo-400">
                {Math.round(job.stage_progress * 100)}%
              </span>
              <p className="text-[10px] text-[#64748B]">Active Stage</p>
            </div>
          </div>
          <div className="mt-3">
            <Progress value={Math.round(job.stage_progress * 100)} />
          </div>
        </CardHeader>

        <CardContent className="pt-6">
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
            {STAGES.map((stage, idx) => {
              const isPast = currentStageIndex > idx;
              const isCurrent = currentStageIndex === idx;
              const isPending = currentStageIndex < idx;
              const isFailedStage = job.status === "FAILED" && currentStageIndex === idx;

              return (
                <div
                  key={stage.key}
                  className={`rounded-xl border p-3.5 transition-all ${
                    isCurrent
                      ? "border-indigo-500/40 bg-indigo-500/10 shadow-lg shadow-indigo-500/5"
                      : isPast
                      ? "border-emerald-500/20 bg-emerald-500/5"
                      : isFailedStage
                      ? "border-red-500/30 bg-red-500/10"
                      : "border-[#1E2638] bg-[#141A28]/40 opacity-60"
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-mono font-semibold text-[#64748B]">
                      0{idx + 1}
                    </span>
                    {isPast && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                    {isCurrent && <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />}
                    {isFailedStage && <AlertTriangle className="h-4 w-4 text-red-400" />}
                    {isPending && <Clock className="h-4 w-4 text-[#475569]" />}
                  </div>
                  <h4 className="text-xs font-semibold text-white">{stage.label}</h4>
                  <p className="text-[10px] text-[#94A3B8] mt-1 leading-snug">{stage.desc}</p>
                </div>
              );
            })}
          </div>

          {job.error_message && (
            <div className="mt-6 rounded-xl border border-red-500/30 bg-red-500/10 p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
                <div>
                  <h5 className="text-xs font-semibold text-red-300">Pipeline Failure Detected</h5>
                  <p className="text-xs text-red-400/90 mt-1 leading-relaxed">
                    {job.error_message}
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
              <Sparkles className="h-4 w-4 text-indigo-400" />
              <span>Extracted Viral Clips</span>
            </h3>
            <p className="text-xs text-[#94A3B8]">
              {job.status === "COMPLETED"
                ? `Ready for export: ${results?.rendered_clips?.length || 0} vertical clips with animated subtitles`
                : "Clips will appear here automatically upon completion"}
            </p>
          </div>
        </div>

        {job.status === "COMPLETED" && results?.rendered_clips && results.rendered_clips.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {results.rendered_clips.map((clip, index) => {
              const candidate = results.candidates?.find((c) => c.clip_id === clip.clip_id);
              const score = clip.virality_score || candidate?.virality_score || 85;
              const hook = clip.hook || candidate?.hook || "Engaging key moment";
              const summary = clip.summary || candidate?.summary || "";
              const category = candidate?.category || "Highlight";
              const duration = clip.duration || candidate?.duration || 30;

              const thumbUrl = jobsApi.getClipThumbnailUrl(job.id, clip.clip_id);
              const videoUrl = jobsApi.getClipVideoUrl(job.id, clip.clip_id);

              return (
                <div
                  key={clip.clip_id}
                  className="group relative flex flex-col overflow-hidden rounded-2xl border border-[#1E2638] bg-[#0F131D] hover:border-indigo-500/40 transition-all duration-200 shadow-lg"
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
                        // Fallback to placeholder if thumbnail is unavailable
                        (e.target as HTMLElement).style.display = "none";
                      }}
                    />

                    {/* Gradient Overlay */}
                    <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/20 to-transparent" />

                    {/* Play Button Overlay */}
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="h-12 w-12 rounded-full bg-indigo-600/90 text-white flex items-center justify-center shadow-xl group-hover:scale-110 group-hover:bg-indigo-500 transition-all duration-200">
                        <Play className="h-5 w-5 fill-current ml-0.5" />
                      </div>
                    </div>

                    {/* Top Badges */}
                    <div className="absolute top-3 left-3 right-3 flex items-center justify-between">
                      <span className="rounded-full bg-black/60 backdrop-blur-md px-2.5 py-1 text-[10px] font-semibold text-white border border-white/10">
                        {category}
                      </span>
                      <span className="rounded-full bg-indigo-600/90 backdrop-blur-md px-2.5 py-1 text-[10px] font-bold text-white shadow">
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
                      <a
                        href={videoUrl}
                        download={`${clip.clip_id}.mp4`}
                        className="inline-flex"
                      >
                        <Button size="sm" className="gap-1.5 text-xs">
                          <Download className="h-3.5 w-3.5" />
                          MP4
                        </Button>
                      </a>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        ) : job.status === "COMPLETED" ? (
          <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D] p-8 text-center text-xs text-[#94A3B8]">
            No clips were generated for this video.
          </div>
        ) : (
          <div className="rounded-2xl border border-dashed border-[#1E2638] bg-[#0F131D]/40 p-12 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-indigo-400 mb-3" />
            <h4 className="text-sm font-semibold text-white">Pipeline in Progress</h4>
            <p className="text-xs text-[#94A3B8] mt-1 max-w-sm mx-auto">
              Julius is processing speech timestamps and rendering 9:16 vertical videos. Finished clips will appear here instantly.
            </p>
          </div>
        )}
      </div>

      {/* Video Player Modal Dialog */}
      {selectedClip && (
        <Dialog open={Boolean(selectedClip)} onOpenChange={() => setSelectedClip(null)}>
          <DialogHeader>
            <DialogTitle className="text-sm truncate">
              {selectedClip.hook || `Clip ${selectedClip.clip_id}`}
            </DialogTitle>
          </DialogHeader>

          <div className="flex flex-col items-center">
            <div className="relative aspect-[9/16] w-full max-w-[320px] rounded-xl overflow-hidden bg-black shadow-2xl border border-[#263147]">
              <video
                src={jobsApi.getClipVideoUrl(job.id, selectedClip.clip_id)}
                controls
                autoPlay
                playsInline
                className="h-full w-full object-contain"
              />
            </div>

            <div className="w-full mt-4 flex items-center justify-between gap-3">
              <span className="text-xs text-[#94A3B8]">
                Format: 1080×1920 (9:16) • H.264 / AAC
              </span>
              <a
                href={jobsApi.getClipVideoUrl(job.id, selectedClip.clip_id)}
                download={`${selectedClip.clip_id}.mp4`}
              >
                <Button size="sm" className="gap-1.5">
                  <Download className="h-3.5 w-3.5" />
                  Download MP4
                </Button>
              </a>
            </div>
          </div>
        </Dialog>
      )}
    </div>
  );
}

