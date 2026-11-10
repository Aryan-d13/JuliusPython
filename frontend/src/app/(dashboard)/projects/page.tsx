"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Film,
  Search,
  Plus,
  ArrowRight,
  RotateCw,
  XCircle,
  FileVideo,
  Globe,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { useJobs, useCancelJob, useRetryJob } from "@/hooks/use-jobs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { formatRelativeTime } from "@/lib/utils";
import { JobStatus } from "@/lib/api/types";

const STATUS_FILTERS = [
  { label: "All Projects", value: "ALL" },
  { label: "Active", value: "ACTIVE" },
  { label: "Completed", value: "COMPLETED" },
  { label: "Failed", value: "FAILED" },
  { label: "Queued", value: "QUEUED" },
];

export default function ProjectsPage() {
  const router = useRouter();
  const [selectedFilter, setSelectedFilter] = React.useState("ALL");
  const [searchQuery, setSearchQuery] = React.useState("");
  const [page, setPage] = React.useState(1);
  const pageSize = 15;

  const statusParam =
    selectedFilter === "ALL" || selectedFilter === "ACTIVE"
      ? undefined
      : selectedFilter;

  const { data, isLoading, refetch } = useJobs({
    status: statusParam,
    limit: pageSize,
    offset: (page - 1) * pageSize,
  });

  const cancelMutation = useCancelJob();
  const retryMutation = useRetryJob();

  const jobs = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.max(Math.ceil(total / pageSize), 1);

  // Filter client-side if "ACTIVE" filter is chosen
  const filteredJobs = jobs.filter((job) => {
    if (selectedFilter === "ACTIVE") {
      if (["COMPLETED", "FAILED", "CANCELLED"].includes(job.status)) {
        return false;
      }
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchId = job.id.toLowerCase().includes(q);
      const matchUrl = job.source_url?.toLowerCase().includes(q);
      const matchPath = job.local_source_path?.toLowerCase().includes(q);
      return matchId || matchUrl || matchPath;
    }
    return true;
  });

  const getStatusBadge = (status: JobStatus) => {
    switch (status) {
      case "COMPLETED":
        return <Badge variant="success">Completed</Badge>;
      case "FAILED":
        return <Badge variant="destructive">Failed</Badge>;
      case "CANCELLED":
        return <Badge variant="secondary">Cancelled</Badge>;
      case "PENDING":
      case "QUEUED":
        return <Badge variant="warning">Pending in Queue</Badge>;
      default:
        return (
          <Badge variant="default" className="animate-pulse">
            {status.replace(/_/g, " ")}
          </Badge>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Projects & Video Pipelines
          </h2>
          <p className="text-xs text-[#94A3B8] mt-1">
            Manage your autonomous transcription, clipping, and video rendering jobs
          </p>
        </div>
        <Link href="/projects/new">
          <Button className="gap-2 shadow-lg shadow-indigo-500/20">
            <Plus className="h-4 w-4" />
            <span>Ingest New Video</span>
          </Button>
        </Link>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        {/* Status Filter Pills */}
        <div className="flex flex-wrap items-center gap-1.5 p-1 rounded-xl bg-[#0F131D] border border-[#1E2638]">
          {STATUS_FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => {
                setSelectedFilter(f.value);
                setPage(1);
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                selectedFilter === f.value
                  ? "bg-[#1E2638] text-white shadow font-semibold"
                  : "text-[#94A3B8] hover:text-white"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        {/* Search Input */}
        <div className="relative w-full md:w-72">
          <Search className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
          <Input
            placeholder="Search by ID or video title..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-9 h-9 text-xs"
          />
        </div>
      </div>

      {/* Projects Table */}
      {isLoading ? (
        <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D] p-12 text-center text-xs text-[#94A3B8]">
          Loading video projects...
        </div>
      ) : filteredJobs.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#1E2638] bg-[#0F131D]/40 p-12 text-center">
          <Film className="mx-auto h-8 w-8 text-[#64748B] mb-3" />
          <h4 className="text-sm font-semibold text-white">No projects found</h4>
          <p className="text-xs text-[#94A3B8] mt-1 max-w-sm mx-auto">
            {searchQuery
              ? "No videos matching your search criteria. Try a different query."
              : "No video projects in this view."}
          </p>
          <Link href="/projects/new" className="inline-block mt-4">
            <Button size="sm" className="gap-2">
              <Plus className="h-4 w-4" />
              Ingest New Video
            </Button>
          </Link>
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-[#1E2638] bg-[#0F131D]">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#1E2638] bg-[#141A28]/60 text-[11px] font-semibold text-[#94A3B8]">
                <tr>
                  <th className="px-5 py-3.5">Source Video</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Current Stage</th>
                  <th className="px-5 py-3.5">Clips</th>
                  <th className="px-5 py-3.5">Submitted</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E2638]">
                {filteredJobs.map((job) => {
                  const title =
                    job.source_url ||
                    job.local_source_path?.split(/[\\/]/).pop() ||
                    job.id;
                  const isUrl = Boolean(job.source_url);
                  const isTerminal = ["COMPLETED", "FAILED", "CANCELLED"].includes(job.status);

                  return (
                    <tr
                      key={job.id}
                      onClick={() => router.push(`/projects/${job.id}`)}
                      className="hover:bg-[#141A28] transition-colors cursor-pointer"
                    >
                      <td className="px-5 py-4 max-w-xs">
                        <div className="flex items-center gap-3">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#1A2234] text-[#94A3B8]">
                            {isUrl ? <Globe className="h-4 w-4" /> : <FileVideo className="h-4 w-4" />}
                          </div>
                          <div className="truncate">
                            <p className="font-semibold text-white truncate max-w-xs">{title}</p>
                            <p className="font-mono text-[10px] text-[#64748B]">
                              {job.id.substring(0, 14)}
                            </p>
                          </div>
                        </div>
                      </td>

                      <td className="px-5 py-4 whitespace-nowrap">
                        {getStatusBadge(job.status)}
                      </td>

                      <td className="px-5 py-4">
                        <div className="max-w-[160px]">
                          <span className="text-slate-300 font-medium truncate block">
                            {job.current_stage || "—"}
                          </span>
                          {job.stage_progress > 0 && job.stage_progress < 1 && (
                            <div className="w-24 mt-1.5">
                              <Progress value={Math.round(job.stage_progress * 100)} />
                            </div>
                          )}
                        </div>
                      </td>

                      <td className="px-5 py-4 whitespace-nowrap">
                        <span className="font-semibold text-white">
                          {job.clips_count || 0}
                        </span>
                        <span className="text-[#64748B] ml-1">clips</span>
                      </td>

                      <td className="px-5 py-4 whitespace-nowrap text-[#64748B]">
                        {formatRelativeTime(job.created_at)}
                      </td>

                      <td className="px-5 py-4 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-end gap-2">
                          {!isTerminal && (
                            <button
                              onClick={() => cancelMutation.mutate(job.id)}
                              title="Cancel Job"
                              className="rounded-lg p-1.5 text-[#64748B] hover:bg-[#1E2638] hover:text-red-400 transition-colors"
                            >
                              <XCircle className="h-4 w-4" />
                            </button>
                          )}
                          {job.status === "FAILED" && (
                            <button
                              onClick={() => retryMutation.mutate(job.id)}
                              title="Retry Job"
                              className="rounded-lg p-1.5 text-[#64748B] hover:bg-[#1E2638] hover:text-indigo-400 transition-colors"
                            >
                              <RotateCw className="h-4 w-4" />
                            </button>
                          )}
                          <Link href={`/projects/${job.id}`}>
                            <button className="rounded-lg p-1.5 text-indigo-400 hover:bg-[#1E2638] hover:text-indigo-300 transition-colors">
                              <ArrowRight className="h-4 w-4" />
                            </button>
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination Controls */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between border-t border-[#1E2638] px-5 py-3 text-xs text-[#94A3B8]">
              <div>
                Page <span className="font-semibold text-white">{page}</span> of{" "}
                <span className="font-semibold text-white">{totalPages}</span>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setPage((p) => Math.max(p - 1, 1))}
                  disabled={page <= 1}
                  className="h-8 px-2.5"
                >
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setPage((p) => Math.min(p + 1, totalPages))}
                  disabled={page >= totalPages}
                  className="h-8 px-2.5"
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

