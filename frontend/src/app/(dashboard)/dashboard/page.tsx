"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Film,
  Sparkles,
  CheckCircle2,
  Clock,
  ArrowRight,
  Plus,
  TrendingUp,
  FileVideo,
  Globe,
  Layers,
  Activity,
  Play,
  RotateCw,
} from "lucide-react";
import { useJobs } from "@/hooks/use-jobs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { formatRelativeTime, formatDuration, getJobDisplayTitle, getJobThumbnail } from "@/lib/utils";
import { JobStatus, Job } from "@/lib/api/types";

export default function DashboardOverviewPage() {
  const router = useRouter();
  const { data, isLoading, refetch } = useJobs({ limit: 50, offset: 0 });

  const jobs = (data?.items || data?.jobs || []) as Job[];
  const totalJobs = data?.total ?? jobs.length;

  const now = Date.now();
  const activeJobs = jobs.filter((j) => {
    if (["COMPLETED", "FAILED", "CANCELLED"].includes(j.status)) return false;
    const lastTime = new Date(j.updated_at || j.created_at).getTime();
    if (!isNaN(lastTime) && now - lastTime > 120 * 60 * 1000) return false;
    return true;
  });
  const completedJobs = jobs.filter((j) => j.status === "COMPLETED");
  const totalClipsGenerated = jobs.reduce((acc, j) => acc + (j.clips_count || 0), 0);

  const getStatusBadge = (status: JobStatus) => {
    switch (status) {
      case "COMPLETED":
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-400">
            Completed
          </span>
        );
      case "FAILED":
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-red-500/30 bg-red-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-red-400">
            Failed
          </span>
        );
      case "CANCELLED":
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-[#212738] bg-[#141824] px-2.5 py-0.5 text-[11px] font-semibold text-[#94A3B8]">
            Cancelled
          </span>
        );
      case "PENDING":
      case "QUEUED":
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-amber-400">
            Queued
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-red-500/40 bg-red-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-red-400 animate-pulse">
            {status}
          </span>
        );
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-16">
      {/* Top Banner / Welcome */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
            Workspace <span className="text-red-500">Overview</span>
          </h1>
          <p className="text-xs sm:text-sm text-[#94A3B8] mt-1">
            Monitor autonomous transcription, virality scoring, and vertical video rendering.
          </p>
        </div>
        <Link href="/create-job">
          <Button className="gap-2 bg-gradient-to-r from-red-600 to-red-500 hover:brightness-110 text-white shadow-lg shadow-red-950/40 font-bold">
            <Plus className="h-4 w-4" />
            <span>Create Clipping Job</span>
          </Button>
        </Link>
      </div>

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Metric 1 */}
        <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-2 shadow-lg">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#94A3B8]">Total Ingested</span>
            <div className="h-8 w-8 rounded-xl bg-red-600/10 text-red-500 border border-red-500/20 flex items-center justify-center">
              <Film className="h-4 w-4" />
            </div>
          </div>
          <div className="text-2xl font-black text-white font-mono">
            {isLoading ? "—" : totalJobs}
          </div>
          <p className="text-[11px] text-[#64748B]">Videos uploaded or linked</p>
        </div>

        {/* Metric 2 */}
        <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-2 shadow-lg">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#94A3B8]">Active Pipelines</span>
            <div className="h-8 w-8 rounded-xl bg-amber-500/10 text-amber-400 border border-amber-500/20 flex items-center justify-center">
              <Activity className="h-4 w-4" />
            </div>
          </div>
          <div className="text-2xl font-black text-white font-mono">
            {isLoading ? "—" : activeJobs.length}
          </div>
          <p className="text-[11px] text-[#64748B]">Currently processing</p>
        </div>

        {/* Metric 3 */}
        <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-2 shadow-lg">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#94A3B8]">Completed Projects</span>
            <div className="h-8 w-8 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center justify-center">
              <CheckCircle2 className="h-4 w-4" />
            </div>
          </div>
          <div className="text-2xl font-black text-white font-mono">
            {isLoading ? "—" : completedJobs.length}
          </div>
          <p className="text-[11px] text-[#64748B]">Successfully rendered</p>
        </div>

        {/* Metric 4 */}
        <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-2 shadow-lg">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#94A3B8]">Total Clips Generated</span>
            <div className="h-8 w-8 rounded-xl bg-red-600/15 text-red-400 border border-red-500/30 flex items-center justify-center">
              <Sparkles className="h-4 w-4" />
            </div>
          </div>
          <div className="text-2xl font-black text-red-500 font-mono">
            {isLoading ? "—" : totalClipsGenerated}
          </div>
          <p className="text-[11px] text-[#64748B]">9:16 vertical viral shorts</p>
        </div>
      </div>

      {/* Quick Ingest Promo Card */}
      <div className="rounded-2xl border border-red-500/30 bg-gradient-to-r from-red-950/30 via-[#0E111A] to-[#0E111A] p-6 sm:p-8 shadow-xl relative overflow-hidden">
        <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-red-500/40 bg-red-500/15 px-3 py-1 text-[11px] font-semibold text-red-300">
              <Sparkles className="h-3 w-3 fill-current" />
              Automated AI Clipping Engine
            </span>
            <h3 className="text-lg sm:text-xl font-extrabold text-white">
              Turn YouTube Videos & Podcasts into Ready-to-Post Clips
            </h3>
            <p className="text-xs sm:text-sm text-[#94A3B8] leading-relaxed">
              Julius ingests your source video, extracts word-level timestamps with Whisper Turbo, ranks hooks with LLM virality scoring, and burns animated subtitles into vertical 9:16 clips.
            </p>
          </div>

          <Link href="/create-job">
            <button className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-red-600 to-red-500 px-5 py-3 text-sm font-bold text-white shadow-lg shadow-red-950/50 hover:brightness-110 active:scale-95 transition-all cursor-pointer shrink-0">
              <Plus className="h-4 w-4" />
              <span>Ingest New Video</span>
            </button>
          </Link>
        </div>
      </div>

      {/* Recent Projects Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-white">Recent Projects</h3>
            <p className="text-xs text-[#64748B]">Latest processing pipelines in your workspace</p>
          </div>
          <Link
            href="/history"
            className="text-xs font-semibold text-red-400 hover:text-red-300 flex items-center gap-1 transition-colors"
          >
            <span>View all in history</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {isLoading ? (
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-8 text-center text-xs text-[#94A3B8]">
            Loading recent projects...
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-12 text-center space-y-3">
            <FileVideo className="mx-auto h-8 w-8 text-[#64748B]" />
            <h4 className="text-sm font-semibold text-white">No projects yet</h4>
            <p className="text-xs text-[#94A3B8] max-w-sm mx-auto">
              Submit your first video link or upload a local file to test the autonomous AI clipping engine.
            </p>
            <Link
              href="/create-job"
              className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-xs font-bold text-white hover:bg-red-500 transition-colors"
            >
              + Create Your First Job
            </Link>
          </div>
        ) : (
          <div className="overflow-hidden rounded-2xl border border-[#1A1F2E] bg-[#0E111A] divide-y divide-[#1A1F2E]">
            {jobs.slice(0, 5).map((job) => {
              const displayTitle = getJobDisplayTitle(job);
              const thumbnailSrc = getJobThumbnail(job);
              const durationStr = formatDuration(job.media_metadata?.duration);

              return (
                <div
                  key={job.id}
                  onClick={() => router.push(`/projects/${job.id}`)}
                  className="flex flex-col sm:flex-row sm:items-center justify-between p-4 hover:bg-[#121520] transition-colors cursor-pointer gap-4"
                >
                  <div className="flex items-center gap-3 overflow-hidden min-w-0 flex-1">
                    {/* Thumbnail Box */}
                    <div className="relative aspect-video w-20 rounded-lg overflow-hidden bg-black shrink-0 border border-[#212738]">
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
                        <div className="h-full w-full flex items-center justify-center bg-[#141824] text-[#64748B]">
                          <FileVideo className="h-4 w-4" />
                        </div>
                      )}
                      {durationStr && durationStr !== "0:00" && (
                        <div className="absolute bottom-1 right-1 rounded bg-black/85 px-1 py-0.2 text-[8px] font-mono text-white">
                          {durationStr}
                        </div>
                      )}
                    </div>

                    <div className="truncate min-w-0">
                      <p className="text-xs sm:text-sm font-bold text-white truncate" title={displayTitle}>
                        {displayTitle}
                      </p>
                      <div className="flex items-center gap-2 mt-0.5 text-[11px] text-[#64748B]">
                        <span>{job.clips_count || 0} clips</span>
                        <span>•</span>
                        <span>{formatRelativeTime(job.created_at)}</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-4 sm:shrink-0 justify-between sm:justify-end">
                    <div className="text-right hidden md:block">
                      <div className="text-xs font-medium text-slate-300">
                        {job.current_stage || job.status}
                      </div>
                      {job.stage_progress > 0 && job.stage_progress < 1 && (
                        <div className="w-24 mt-1">
                          <Progress value={Math.round(job.stage_progress * 100)} />
                        </div>
                      )}
                    </div>

                    <div className="flex items-center gap-3">
                      {getStatusBadge(job.status)}
                      <ArrowRight className="h-4 w-4 text-[#64748B]" />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
