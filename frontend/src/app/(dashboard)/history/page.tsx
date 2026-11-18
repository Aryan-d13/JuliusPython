"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Clock,
  Search,
  Filter,
  ArrowUpDown,
  ExternalLink,
  Layers,
  Globe,
  MessageSquare,
  CheckCircle2,
  AlertTriangle,
  Play,
  Download,
  FolderOpen,
  ChevronDown,
  ChevronUp,
  Film,
  Calendar,
  Sparkles,
  Smartphone,
  Eye,
  Check,
  Loader2,
  FileVideo,
} from "lucide-react";
import { useJobs, useJobResults } from "@/hooks/use-jobs";
import { Job, RenderedClip } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";
import { Dialog, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { SafeVideoPlayer } from "@/components/ui/safe-video-player";
import { cn, formatDuration, getJobDisplayTitle, getJobThumbnail, downloadClipFile } from "@/lib/utils";

// Expandable Job History Card
function HistoryJobCard({
  job,
  isInitiallyExpanded = false,
  onOpenClipModal,
}: {
  job: Job;
  isInitiallyExpanded?: boolean;
  onOpenClipModal: (clip: RenderedClip, job: Job) => void;
}) {
  const router = useRouter();
  const [isExpanded, setIsExpanded] = React.useState(isInitiallyExpanded);
  const [isDownloadingAll, setIsDownloadingAll] = React.useState(false);

  // Fetch real clips when expanded and job is completed
  const { data: results, isLoading: isLoadingResults } = useJobResults(
    job.id,
    isExpanded && job.status === "COMPLETED"
  );

  const clips = results?.rendered_clips || [];
  const isFailed = job.status === "FAILED";

  const displayTitle = getJobDisplayTitle(job);
  const thumbnailSrc = getJobThumbnail(job);
  const durationStr = formatDuration(job.media_metadata?.duration);

  const displayUrl = job.source_url
    ? job.source_url.replace(/^https?:\/\/(www\.)?/, "")
    : "Local File Upload";

  const formattedDate = React.useMemo(() => {
    if (!job.created_at) return "Recent";
    try {
      const d = new Date(job.created_at);
      return d.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
      });
    } catch {
      return "Recent";
    }
  }, [job.created_at]);

  const handleDownloadAll = async () => {
    if (clips.length === 0) return;
    setIsDownloadingAll(true);
    toast.info("Downloading clips...", `Starting batch download of ${clips.length} MP4 files`);
    try {
      for (const clip of clips) {
        await downloadClipFile(
          jobsApi.getClipVideoUrl(job.id, clip.clip_id, true),
          `${clip.clip_id}.mp4`
        );
        await new Promise((r) => setTimeout(r, 400));
      }
      toast.success("Download Complete", `Saved ${clips.length} clips to your device`);
    } catch (err: any) {
      toast.error("Download Failed", err.message);
    } finally {
      setIsDownloadingAll(false);
    }
  };

  return (
    <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] overflow-hidden transition-all duration-200 hover:border-[#283045] shadow-lg">
      {/* Top Header Row */}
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

            {/* Title & Metadata */}
            <div className="min-w-0 flex-1 space-y-2">
              <h3 className="text-sm sm:text-base font-bold text-white truncate leading-snug" title={displayTitle}>
                {displayTitle}
              </h3>

              {/* Source Link */}
              <div className="flex items-center gap-1.5 text-xs text-[#64748B] hover:text-[#94A3B8] transition-colors truncate">
                <span className="truncate">{displayUrl}</span>
                {job.source_url && (
                  <a
                    href={job.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="shrink-0 p-0.5"
                  >
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>

              {/* Badges / Metadata row */}
              <div className="flex flex-wrap items-center gap-3 pt-0.5 text-xs text-[#94A3B8]">
                <span className="flex items-center gap-1 text-[11px]">
                  <Calendar className="h-3 w-3 text-[#64748B]" />
                  <span>{formattedDate}</span>
                </span>

                <span className="flex items-center gap-1 text-[11px]">
                  <Layers className="h-3 w-3 text-[#64748B]" />
                  <span>{job.clips_count || clips.length || job.target_clip_count || 5} clips</span>
                </span>

                <span className="flex items-center gap-1 text-[11px] capitalize">
                  <Globe className="h-3 w-3 text-[#64748B]" />
                  <span>{job.video_language || "English"}</span>
                </span>

                <span className="flex items-center gap-1 text-[11px]">
                  <MessageSquare className="h-3 w-3 text-[#64748B]" />
                  <span>{job.copy_language === "hi" ? "Hindi (POV)" : "English (POV)"}</span>
                </span>
              </div>
            </div>
          </div>

          {/* Status Badge & Accordion Toggle */}
          <div className="flex items-center gap-3 shrink-0 self-start sm:self-center">
            {job.status === "COMPLETED" ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Completed</span>
              </span>
            ) : job.status === "FAILED" ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-red-500/30 bg-red-500/10 px-3 py-1 text-xs font-semibold text-red-400">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span>Failed</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-400">
                <Clock className="h-3.5 w-3.5" />
                <span>{job.status}</span>
              </span>
            )}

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
      </div>

      {/* Generated Clips Gallery (when expanded) */}
      {isExpanded && !isFailed && (
        <div className="border-t border-[#161A26] bg-[#0A0C13] p-5 sm:p-6 space-y-4">
          {/* Section Header with Action Buttons */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Film className="h-4 w-4 text-red-400" />
              <h4 className="text-sm font-bold text-white">
                Generated Clips ({clips.length > 0 ? clips.length : job.clips_count || 0})
              </h4>
            </div>

            <div className="flex items-center gap-2.5">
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

              <button
                onClick={() => router.push("/library")}
                className="flex items-center gap-1.5 rounded-xl border border-[#212738] bg-[#121520] px-3 py-1.5 text-xs font-semibold text-[#94A3B8] hover:text-white hover:border-red-500/40 transition-colors cursor-pointer"
              >
                <FolderOpen className="h-3.5 w-3.5" />
                <span>Open in Library</span>
              </button>
            </div>
          </div>

          {/* Clips Grid / Carousel */}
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
                    onClick={() => onOpenClipModal(clip, job)}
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
                        src={jobsApi.getClipThumbnailUrl(job.id, clip.clip_id)}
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
              No rendered clips available for this job yet.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function JobHistoryPage() {
  const { data: jobList } = useJobs({ limit: 100 });
  const [searchQuery, setSearchQuery] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("ALL");
  const [selectedClipModal, setSelectedClipModal] = React.useState<{ clip: RenderedClip; job: Job } | null>(null);
  const [modalBlobUrl, setModalBlobUrl] = React.useState<string | null>(null);
  const [isModalBuffering, setIsModalBuffering] = React.useState<boolean>(true);
  const [bufferPercent, setBufferPercent] = React.useState<number>(0);

  const jobs = (jobList?.items || jobList?.jobs || []) as Job[];

  // Filter completed and past jobs
  const filteredJobs = React.useMemo(() => {
    return jobs.filter((j) => {
      // Search matching
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const title = getJobDisplayTitle(j).toLowerCase();
        const matchesUrl = j.source_url?.toLowerCase().includes(q);
        const matchesId = j.id.toLowerCase().includes(q);
        const matchesCustom = j.custom_job_id?.toLowerCase().includes(q);
        if (!title.includes(q) && !matchesUrl && !matchesId && !matchesCustom) return false;
      }

      // Status matching
      if (statusFilter === "COMPLETED") return j.status === "COMPLETED";
      if (statusFilter === "FAILED") return j.status === "FAILED";
      return true;
    });
  }, [jobs, searchQuery, statusFilter]);

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-16">
      {/* Header & Search Bar */}
      <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-2.5">
            <Clock className="h-6 w-6 text-red-500" />
            <span>Job <span className="text-red-500">History</span></span>
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-[#94A3B8]">
            View all your past jobs, their status, and generated clips.
          </p>
        </div>

        {/* Search & Filters */}
        <div className="flex flex-wrap items-center gap-2.5 w-full lg:w-auto">
          {/* Search Box */}
          <div className="relative flex-1 sm:w-64">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#64748B]">
              <Search className="h-3.5 w-3.5" />
            </div>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search jobs, videos, or topics..."
              className="w-full rounded-xl border border-[#1A1F2E] bg-[#0E111A] pl-9 pr-3 py-2 text-xs text-white placeholder-[#64748B] focus:border-red-500 focus:outline-none transition-colors"
            />
          </div>

          {/* Status Dropdown */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-[#1A1F2E] bg-[#0E111A] px-3 py-2 text-xs text-white appearance-none cursor-pointer focus:border-red-500 focus:outline-none"
          >
            <option value="ALL">All Status</option>
            <option value="COMPLETED">Completed</option>
            <option value="FAILED">Failed</option>
          </select>
        </div>
      </div>

      {/* History Jobs List */}
      <div className="space-y-4">
        {filteredJobs.length > 0 ? (
          filteredJobs.map((job, idx) => (
            <HistoryJobCard
              key={job.id}
              job={job}
              isInitiallyExpanded={idx === 0}
              onOpenClipModal={(clip, job) => setSelectedClipModal({ clip, job })}
            />
          ))
        ) : (
          <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-12 text-center space-y-3">
            <Clock className="mx-auto h-8 w-8 text-[#64748B]" />
            <h4 className="text-sm font-semibold text-white">No jobs found</h4>
            <p className="text-xs text-[#94A3B8] max-w-sm mx-auto">
              {searchQuery
                ? "No jobs matched your search criteria."
                : "You haven't run any clipping jobs yet."}
            </p>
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
