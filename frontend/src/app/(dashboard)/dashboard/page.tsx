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
  Play,
  TrendingUp,
  AlertCircle,
  FileVideo,
  Globe,
} from "lucide-react";
import { useJobs } from "@/hooks/use-jobs";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { formatRelativeTime } from "@/lib/utils";
import { JobStatus } from "@/lib/api/types";

export default function DashboardOverviewPage() {
  const router = useRouter();
  const { data, isLoading } = useJobs({ limit: 10, offset: 0 });

  const jobs = data?.items || [];
  const totalJobs = data?.total || 0;

  const activeJobs = jobs.filter(
    (j) => !["COMPLETED", "FAILED", "CANCELLED"].includes(j.status)
  );
  const completedJobs = jobs.filter((j) => j.status === "COMPLETED");
  const totalClipsGenerated = jobs.reduce((acc, j) => acc + (j.clips_count || 0), 0);

  const getStatusBadge = (status: JobStatus) => {
    switch (status) {
      case "COMPLETED":
        return <Badge variant="success">Completed</Badge>;
      case "FAILED":
        return <Badge variant="destructive">Failed</Badge>;
      case "CANCELLED":
        return <Badge variant="secondary">Cancelled</Badge>;
      case "QUEUED":
        return <Badge variant="warning">Queued</Badge>;
      default:
        return (
          <Badge variant="default" className="animate-pulse">
            {status.replace(/_/g, " ")}
          </Badge>
        );
    }
  };

  return (
    <div className="space-y-8">
      {/* Top Banner / Welcome */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Workspace Overview
          </h2>
          <p className="text-xs text-[#94A3B8] mt-1">
            Monitor autonomous transcription, virality scoring, and vertical video rendering
          </p>
        </div>
        <Link href="/projects/new">
          <Button className="gap-2 shadow-lg shadow-indigo-500/20">
            <Plus className="h-4 w-4" />
            <span>Ingest New Video</span>
          </Button>
        </Link>
      </div>

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="bg-[#0F131D] border-[#1E2638]">
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-xs font-medium text-[#94A3B8]">
              Total Ingested
            </CardTitle>
            <div className="h-8 w-8 rounded-lg bg-indigo-500/10 flex items-center justify-center text-indigo-400">
              <Film className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-white">
              {isLoading ? "—" : totalJobs}
            </div>
            <p className="text-[11px] text-[#64748B] mt-1">
              Source videos uploaded or linked
            </p>
          </CardContent>
        </Card>

        <Card className="bg-[#0F131D] border-[#1E2638]">
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-xs font-medium text-[#94A3B8]">
              Active Pipelines
            </CardTitle>
            <div className="h-8 w-8 rounded-lg bg-amber-500/10 flex items-center justify-center text-amber-400">
              <Clock className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-white">
              {isLoading ? "—" : activeJobs.length}
            </div>
            <p className="text-[11px] text-[#64748B] mt-1">
              Transcribing, analyzing & rendering
            </p>
          </CardContent>
        </Card>

        <Card className="bg-[#0F131D] border-[#1E2638]">
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-xs font-medium text-[#94A3B8]">
              Completed Projects
            </CardTitle>
            <div className="h-8 w-8 rounded-lg bg-emerald-500/10 flex items-center justify-center text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-white">
              {isLoading ? "—" : completedJobs.length}
            </div>
            <p className="text-[11px] text-[#64748B] mt-1">
              Successfully processed to completion
            </p>
          </CardContent>
        </Card>

        <Card className="bg-[#0F131D] border-[#1E2638]">
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-xs font-medium text-[#94A3B8]">
              Clips Generated
            </CardTitle>
            <div className="h-8 w-8 rounded-lg bg-purple-500/10 flex items-center justify-center text-purple-400">
              <Sparkles className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-white">
              {isLoading ? "—" : totalClipsGenerated}
            </div>
            <p className="text-[11px] text-[#64748B] mt-1">
              Vertical 9:16 viral short clips ready
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Quick Launch Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-indigo-500/30 bg-gradient-to-r from-indigo-900/30 via-[#0F131D] to-[#0F131D] p-6 shadow-xl">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div className="max-w-xl">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/20 px-2.5 py-0.5 text-xs font-semibold text-indigo-300 mb-2">
              <TrendingUp className="h-3 w-3" />
              Automated AI Clip Extraction
            </span>
            <h3 className="text-lg font-bold text-white">
              Turn long videos into viral social moments
            </h3>
            <p className="text-xs text-[#94A3B8] mt-1 leading-relaxed">
              Julius ingests your YouTube link or MP4, transcribes with Whisper Turbo, ranks hooks with Gemini, and burns animated karaoke subtitles into crisp 9:16 vertical videos.
            </p>
          </div>
          <Link href="/projects/new">
            <Button size="lg" className="shrink-0 gap-2 font-semibold">
              <Plus className="h-4 w-4" />
              Start New Project
            </Button>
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
            href="/projects"
            className="text-xs font-medium text-indigo-400 hover:text-indigo-300 flex items-center gap-1 transition-colors"
          >
            <span>View all projects</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {isLoading ? (
          <div className="rounded-xl border border-[#1E2638] bg-[#0F131D] p-8 text-center text-xs text-[#94A3B8]">
            Loading projects...
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[#1E2638] bg-[#0F131D]/50 p-12 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/10 text-indigo-400 mb-4">
              <FileVideo className="h-6 w-6" />
            </div>
            <h4 className="text-base font-semibold text-white">No projects yet</h4>
            <p className="text-xs text-[#94A3B8] mt-1 max-w-sm mx-auto">
              Submit your first video link or upload a local file to test the autonomous AI clipping engine.
            </p>
            <Link href="/projects/new" className="inline-block mt-4">
              <Button size="sm" className="gap-2">
                <Plus className="h-4 w-4" />
                Ingest Your First Video
              </Button>
            </Link>
          </div>
        ) : (
          <div className="overflow-hidden rounded-xl border border-[#1E2638] bg-[#0F131D]">
            <div className="divide-y divide-[#1E2638]">
              {jobs.slice(0, 5).map((job) => {
                const isUrl = Boolean(job.source_url);
                const title =
                  job.source_url ||
                  job.local_source_path?.split(/[\\/]/).pop() ||
                  job.id;

                return (
                  <div
                    key={job.id}
                    onClick={() => router.push(`/projects/${job.id}`)}
                    className="flex flex-col sm:flex-row sm:items-center justify-between p-4 hover:bg-[#141A28] transition-colors cursor-pointer gap-3"
                  >
                    <div className="flex items-center gap-3 overflow-hidden">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#1A2234] border border-[#263147] text-[#94A3B8]">
                        {isUrl ? <Globe className="h-4 w-4" /> : <FileVideo className="h-4 w-4" />}
                      </div>
                      <div className="truncate">
                        <p className="text-xs font-semibold text-white truncate max-w-md">
                          {title}
                        </p>
                        <div className="flex items-center gap-2 mt-0.5 text-[11px] text-[#64748B]">
                          <span>ID: {job.id.substring(0, 16)}</span>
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
          </div>
        )}
      </div>
    </div>
  );
}

