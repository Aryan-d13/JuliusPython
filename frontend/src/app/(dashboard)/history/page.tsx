"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Clock,
  Search,
  Filter,
  ArrowUpDown,
  Play,
  Download,
  FolderOpen,
  MoreVertical,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  XCircle,
  Calendar,
  Layers,
  Globe,
  MessageSquare,
  ExternalLink,
  Film,
  Eye,
  Smartphone,
  Check,
  Copy,
} from "lucide-react";
import { useJobs } from "@/hooks/use-jobs";
import { Job, RenderedClip } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";
import { Dialog, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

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

  const clips = job.rendered_clips || [];
  const hasClips = clips.length > 0;
  const isFailed = job.status === "FAILED";

  const displayUrl = job.source_url
    ? job.source_url.replace("https://www.", "").replace("https://", "")
    : "Local File Upload";

  const formattedDate = React.useMemo(() => {
    if (!job.created_at) return "Nov 11, 2026 at 8:24 PM";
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
      return "Nov 11, 2026 at 8:24 PM";
    }
  }, [job.created_at]);

  const handleDownloadAll = async () => {
    if (clips.length === 0) return;
    setIsDownloadingAll(true);
    toast.info("Downloading clips...", `Starting batch download of ${clips.length} MP4 files`);
    try {
      // Trigger download for each clip sequentially
      for (const clip of clips) {
        const link = document.createElement("a");
        link.href = jobsApi.getClipVideoUrl(job.id, clip.clip_id);
        link.download = `${clip.clip_id}.mp4`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        await new Promise((r) => setTimeout(r, 400));
      }
      toast.success("Download Complete", `Saved ${clips.length} clips to downloads`);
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
                {job.duration_seconds
                  ? `${Math.floor(job.duration_seconds / 60)}:${String(
                      Math.floor(job.duration_seconds % 60)
                    ).padStart(2, "0")}`
                  : "1:42:08"}
              </div>
            </div>

            {/* Title & Metadata */}
            <div className="min-w-0 flex-1 space-y-2">
              <h3 className="text-sm sm:text-base font-bold text-white truncate leading-snug">
                {job.custom_job_id || "The Future of AI (Full Podcast)"}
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
                  <span>{clips.length || job.target_clip_count || 5} clips</span>
                </span>
                <span className="flex items-center gap-1 text-[11px]">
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

          {/* Right Status Badge & Actions */}
          <div className="flex items-center gap-3 shrink-0 self-start sm:self-center">
            {isFailed ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-red-500/30 bg-red-500/10 px-3 py-1 text-xs font-semibold text-red-400">
                <XCircle className="h-3.5 w-3.5" />
                <span>Failed</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Completed</span>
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

        {/* 5-Stage Completed Flow (visible when expanded) */}
        {isExpanded && !isFailed && (
          <div className="pt-2 border-t border-[#161A26]">
            <div className="grid grid-cols-5 gap-2 text-center text-xs">
              <div className="flex flex-col items-center">
                <div className="h-7 w-7 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center mb-1">
                  <Check className="h-3.5 w-3.5" />
                </div>
                <span className="font-bold text-white text-[10px]">Pending</span>
                <span className="text-[9px] text-[#64748B]">✓ Done</span>
              </div>
              <div className="flex flex-col items-center">
                <div className="h-7 w-7 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center mb-1">
                  <Check className="h-3.5 w-3.5" />
                </div>
                <span className="font-bold text-white text-[10px]">Downloading</span>
                <span className="text-[9px] text-[#64748B]">✓ Done</span>
              </div>
              <div className="flex flex-col items-center">
                <div className="h-7 w-7 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center mb-1">
                  <Check className="h-3.5 w-3.5" />
                </div>
                <span className="font-bold text-white text-[10px]">Transcribing</span>
                <span className="text-[9px] text-[#64748B]">✓ Done</span>
              </div>
              <div className="flex flex-col items-center">
                <div className="h-7 w-7 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center mb-1">
                  <Check className="h-3.5 w-3.5" />
                </div>
                <span className="font-bold text-white text-[10px]">Analysing</span>
                <span className="text-[9px] text-[#64748B]">✓ Done</span>
              </div>
              <div className="flex flex-col items-center">
                <div className="h-7 w-7 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center mb-1">
                  <Check className="h-3.5 w-3.5" />
                </div>
                <span className="font-bold text-white text-[10px]">Rendering</span>
                <span className="text-[9px] text-[#64748B]">✓ Done</span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Generated Clips Gallery (when expanded) */}
      {isExpanded && !isFailed && (
        <div className="border-t border-[#161A26] bg-[#0A0C13] p-5 sm:p-6 space-y-4">
          {/* Section Header with Action Buttons */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Film className="h-4 w-4 text-red-400" />
              <h4 className="text-sm font-bold text-white">
                Generated Clips ({clips.length})
              </h4>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                onClick={handleDownloadAll}
                disabled={isDownloadingAll}
                className="flex items-center gap-1.5 rounded-xl border border-[#212738] bg-[#121520] px-3 py-1.5 text-xs font-semibold text-white hover:border-red-500/40 hover:bg-[#181D2C] transition-colors cursor-pointer"
              >
                <Download className="h-3.5 w-3.5 text-red-400" />
                <span>Download All</span>
              </button>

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
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
            {clips.map((clip, idx) => {
              const hook = clip.hook || `Clip ${idx + 1}`;
              const povText = clip.pov_hi || clip.pov_en || hook;
              const duration = clip.duration || 30;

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

                    {/* Burned Red POV Headline Preview */}
                    <div className="absolute top-3 inset-x-2 text-center">
                      <span className="font-extrabold text-[10px] text-red-500 tracking-wider uppercase leading-tight line-clamp-2 drop-shadow-[0_2px_4px_rgba(0,0,0,0.9)]">
                        {povText}
                      </span>
                    </div>

                    {/* Play button */}
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="h-8 w-8 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                        <Play className="h-3.5 w-3.5 fill-current ml-0.5" />
                      </div>
                    </div>

                    {/* Duration badge */}
                    <div className="absolute bottom-2 right-2 rounded bg-black/80 px-1.5 py-0.2 text-[9px] font-mono text-white">
                      0:{String(Math.round(duration)).padStart(2, "0")}
                    </div>
                  </div>

                  {/* Card Footer Info */}
                  <div className="p-2.5 space-y-1">
                    <p className="text-[11px] font-bold text-white truncate">
                      {String(idx + 1).padStart(2, "0")}. {hook}
                    </p>
                    <div className="flex items-center justify-between text-[10px] text-[#64748B]">
                      <span className="flex items-center gap-1">
                        <Eye className="h-2.5 w-2.5" /> {clip.virality_score ? `${clip.virality_score * 120}` : "12.4K"}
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

  const jobs = (jobList?.items || jobList?.jobs || []) as Job[];

  // Filter completed and past jobs
  const filteredJobs = React.useMemo(() => {
    return jobs.filter((j) => {
      // Search matching
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesUrl = j.source_url?.toLowerCase().includes(q);
        const matchesId = j.id.toLowerCase().includes(q);
        const matchesCustom = j.custom_job_id?.toLowerCase().includes(q);
        if (!matchesUrl && !matchesId && !matchesCustom) return false;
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

        {/* Search & Filter Controls */}
        <div className="flex flex-wrap items-center gap-2.5 w-full lg:w-auto">
          {/* Search Input */}
          <div className="relative flex-1 sm:w-64">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#64748B]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search jobs, videos, or topics..."
              className="w-full rounded-xl border border-[#212738] bg-[#0E111A] pl-9 pr-3 py-2 text-xs text-white placeholder-[#64748B] focus:border-red-500 focus:outline-none"
            />
          </div>

          {/* Status Dropdown */}
          <div className="relative">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-[#212738] bg-[#0E111A] px-3 py-2 text-xs text-white appearance-none cursor-pointer pr-8 focus:border-red-500 focus:outline-none"
            >
              <option value="ALL">All Status</option>
              <option value="COMPLETED">Completed</option>
              <option value="FAILED">Failed</option>
            </select>
            <Filter className="absolute right-2.5 top-1/2 -translate-y-1/2 h-3 w-3 text-[#64748B] pointer-events-none" />
          </div>

          {/* Sort Dropdown */}
          <div className="relative">
            <select className="rounded-xl border border-[#212738] bg-[#0E111A] px-3 py-2 text-xs text-white appearance-none cursor-pointer pr-8 focus:border-red-500 focus:outline-none">
              <option>Newest First</option>
              <option>Oldest First</option>
            </select>
            <ArrowUpDown className="absolute right-2.5 top-1/2 -translate-y-1/2 h-3 w-3 text-[#64748B] pointer-events-none" />
          </div>
        </div>
      </div>

      {/* History Cards List */}
      <div className="space-y-4">
        {filteredJobs.length > 0 ? (
          filteredJobs.map((job, idx) => (
            <HistoryJobCard
              key={job.id}
              job={job}
              isInitiallyExpanded={idx === 0}
              onOpenClipModal={(clip, j) => setSelectedClipModal({ clip, job: j })}
            />
          ))
        ) : (
          <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-12 text-center space-y-3">
            <Clock className="mx-auto h-8 w-8 text-[#64748B]" />
            <h4 className="text-sm font-semibold text-white">No job history found</h4>
            <p className="text-xs text-[#94A3B8] max-w-sm mx-auto">
              Completed and past jobs will appear here automatically.
            </p>
          </div>
        )}
      </div>

      {/* Video Player Modal Dialog */}
      {selectedClipModal && (
        <Dialog
          open={Boolean(selectedClipModal)}
          onOpenChange={() => setSelectedClipModal(null)}
        >
          <DialogHeader>
            <DialogTitle className="text-sm font-bold text-white truncate">
              {selectedClipModal.clip.hook || `Clip ${selectedClipModal.clip.clip_id}`}
            </DialogTitle>
          </DialogHeader>

          <div className="flex flex-col items-center">
            <div className="relative aspect-[9/16] w-full max-w-[320px] rounded-xl overflow-hidden bg-black shadow-2xl border border-red-500/40">
              <video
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
              />
            </div>

            <div className="w-full mt-4 flex items-center justify-between gap-3">
              <span className="text-xs text-[#94A3B8]">
                Format: 1080×1920 (9:16) • H.264 / AAC
              </span>
              <a
                href={jobsApi.getClipVideoUrl(
                  selectedClipModal.job.id,
                  selectedClipModal.clip.clip_id
                )}
                download={`${selectedClipModal.clip.clip_id}.mp4`}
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

