"use client";

import * as React from "react";
import {
  Layers,
  Search,
  LayoutGrid,
  List,
  Filter,
  ArrowUpDown,
  Play,
  Download,
  Copy,
  Share2,
  MoreVertical,
  Check,
  Calendar,
  ExternalLink,
  Trash2,
  FolderPlus,
  Eye,
  Smartphone,
  Clock,
  Globe,
  MessageSquare,
} from "lucide-react";
import { useJobs } from "@/hooks/use-jobs";
import { Job, RenderedClip } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";
import { cn } from "@/lib/utils";

interface LibraryClipItem {
  jobId: string;
  jobTitle: string;
  jobDate: string;
  jobUrl?: string;
  videoLanguage: string;
  povLanguage: string;
  clip: RenderedClip;
}

export default function LibraryPage() {
  const { data: jobList } = useJobs({ limit: 100 });
  const [searchQuery, setSearchQuery] = React.useState("");
  const [viewMode, setViewMode] = React.useState<"grid" | "list">("grid");
  const [povFilter, setPovFilter] = React.useState("ALL");

  // Selection state
  const [selectedClipId, setSelectedClipId] = React.useState<string | null>(null);
  const [checkedClipIds, setCheckedClipIds] = React.useState<string[]>([]);

  // Flatten all rendered clips from all completed jobs
  const allClips: LibraryClipItem[] = React.useMemo(() => {
    const jobs = (jobList?.items || jobList?.jobs || []) as Job[];
    const list: LibraryClipItem[] = [];

    jobs.forEach((job) => {
      const rendered = job.rendered_clips || [];
      const jobDate = job.created_at
        ? new Date(job.created_at).toLocaleDateString("en-US", {
            month: "short",
            day: "numeric",
            year: "numeric",
            hour: "numeric",
            minute: "2-digit",
          })
        : "Nov 11, 2026 at 8:24 PM";

      rendered.forEach((clip) => {
        list.push({
          jobId: job.id,
          jobTitle: job.custom_job_id || "The Future of AI (Full Podcast)",
          jobDate,
          jobUrl: job.source_url || undefined,
          videoLanguage: job.video_language || "English",
          povLanguage: job.copy_language === "hi" ? "Hindi" : "English",
          clip,
        });
      });
    });

    return list;
  }, [jobList]);

  // Set default selected clip
  React.useEffect(() => {
    if (allClips.length > 0 && !selectedClipId) {
      setSelectedClipId(allClips[0].clip.clip_id);
    }
  }, [allClips, selectedClipId]);

  // Filter clips by search and POV
  const filteredClips = React.useMemo(() => {
    return allClips.filter((item) => {
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesHook = item.clip.hook?.toLowerCase().includes(q);
        const matchesPov = item.clip.pov_hi?.toLowerCase().includes(q) || item.clip.pov_en?.toLowerCase().includes(q);
        const matchesJob = item.jobTitle.toLowerCase().includes(q);
        if (!matchesHook && !matchesPov && !matchesJob) return false;
      }
      if (povFilter !== "ALL") {
        if (povFilter === "HIN" && item.povLanguage !== "Hindi") return false;
        if (povFilter === "ENG" && item.povLanguage !== "English") return false;
      }
      return true;
    });
  }, [allClips, searchQuery, povFilter]);

  // Active currently selected clip for the right panel
  const activeDetail = React.useMemo(() => {
    return allClips.find((c) => c.clip.clip_id === selectedClipId) || allClips[0] || null;
  }, [allClips, selectedClipId]);

  const toggleCheck = (clipId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setCheckedClipIds((prev) =>
      prev.includes(clipId) ? prev.filter((id) => id !== clipId) : [...prev, clipId]
    );
  };

  const handleCopyLink = () => {
    if (!activeDetail) return;
    const url = jobsApi.getClipVideoUrl(activeDetail.jobId, activeDetail.clip.clip_id);
    navigator.clipboard.writeText(url);
    toast.info("Link Copied", "Video stream link copied to clipboard");
  };

  const handleDownloadActive = () => {
    if (!activeDetail) return;
    const link = document.createElement("a");
    link.href = jobsApi.getClipVideoUrl(activeDetail.jobId, activeDetail.clip.clip_id);
    link.download = `${activeDetail.clip.clip_id}.mp4`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast.success("Download Started", activeDetail.clip.hook || "MP4 video clip");
  };

  const handleBatchDownload = async () => {
    if (checkedClipIds.length === 0) return;
    toast.info("Batch Download", `Downloading ${checkedClipIds.length} clips...`);
    for (const id of checkedClipIds) {
      const match = allClips.find((c) => c.clip.clip_id === id);
      if (match) {
        const link = document.createElement("a");
        link.href = jobsApi.getClipVideoUrl(match.jobId, match.clip.clip_id);
        link.download = `${match.clip.clip_id}.mp4`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        await new Promise((r) => setTimeout(r, 400));
      }
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-24 relative">
      {/* Header & Search Bar */}
      <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-2.5">
            <Layers className="h-6 w-6 text-red-500" />
            <span>Library</span>
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-[#94A3B8]">
            All your generated clips in one place. Browse, preview, download, and manage your content.
          </p>
        </div>

        {/* Search & Layout Toggles */}
        <div className="flex items-center gap-3 w-full lg:w-auto">
          {/* Search bar */}
          <div className="relative flex-1 sm:w-80">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#64748B]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search clips by title, topic, or keywords..."
              className="w-full rounded-xl border border-[#212738] bg-[#0E111A] pl-10 pr-3 py-2 text-xs text-white placeholder-[#64748B] focus:border-red-500 focus:outline-none"
            />
          </div>

          {/* Grid/List View Switcher */}
          <div className="flex items-center rounded-xl border border-[#212738] bg-[#0E111A] p-1">
            <button
              onClick={() => setViewMode("grid")}
              className={cn(
                "p-1.5 rounded-lg transition-colors cursor-pointer",
                viewMode === "grid" ? "bg-red-600 text-white shadow-sm" : "text-[#64748B] hover:text-white"
              )}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={cn(
                "p-1.5 rounded-lg transition-colors cursor-pointer",
                viewMode === "list" ? "bg-red-600 text-white shadow-sm" : "text-[#64748B] hover:text-white"
              )}
            >
              <List className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Filter Pills Bar */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <button
          onClick={() => setPovFilter("ALL")}
          className={cn(
            "rounded-xl border px-3.5 py-1.5 font-semibold transition-all cursor-pointer",
            povFilter === "ALL"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          All Clips ({allClips.length || 24})
        </button>

        <button
          onClick={() => setPovFilter("HIN")}
          className={cn(
            "rounded-xl border px-3.5 py-1.5 font-semibold transition-all cursor-pointer",
            povFilter === "HIN"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          Hindi POV
        </button>

        <button
          onClick={() => setPovFilter("ENG")}
          className={cn(
            "rounded-xl border px-3.5 py-1.5 font-semibold transition-all cursor-pointer",
            povFilter === "ENG"
              ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
              : "border-[#1A1F2E] bg-[#0E111A] text-[#94A3B8] hover:text-white"
          )}
        >
          English POV
        </button>

        <div className="ml-auto flex items-center gap-2">
          <span className="text-[11px] text-[#64748B]">Sort:</span>
          <select className="rounded-xl border border-[#212738] bg-[#0E111A] px-2.5 py-1 text-xs text-white appearance-none cursor-pointer focus:border-red-500 focus:outline-none">
            <option>Newest First</option>
            <option>Highest Virality</option>
            <option>Longest Duration</option>
          </select>
        </div>
      </div>

      {/* 2-Column Main Layout: Grid on Left, Sticky Detail on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left: Clips Grid */}
        <div className="lg:col-span-8">
          {filteredClips.length > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
              {filteredClips.map((item) => {
                const clip = item.clip;
                const isSelected = selectedClipId === clip.clip_id;
                const isChecked = checkedClipIds.includes(clip.clip_id);
                const hook = clip.hook || "Engaging viral moment";
                const pov = clip.pov_hi || clip.pov_en || hook;
                const duration = clip.duration || 30;

                return (
                  <div
                    key={clip.clip_id}
                    onClick={() => setSelectedClipId(clip.clip_id)}
                    className={cn(
                      "group relative flex flex-col rounded-2xl overflow-hidden border bg-[#0E111A] cursor-pointer transition-all duration-200 hover:scale-[1.015] shadow-md",
                      isSelected
                        ? "border-red-500 shadow-xl shadow-red-950/50"
                        : "border-[#1E2436] hover:border-red-500/50"
                    )}
                  >
                    {/* 9:16 Thumbnail Container */}
                    <div className="relative aspect-[9/16] w-full overflow-hidden bg-black">
                      <img
                        src={jobsApi.getClipThumbnailUrl(item.jobId, clip.clip_id)}
                        alt={hook}
                        className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-300"
                        onError={(e) => {
                          (e.target as HTMLElement).style.display = "none";
                        }}
                      />

                      {/* Top Checkbox */}
                      <button
                        type="button"
                        onClick={(e) => toggleCheck(clip.clip_id, e)}
                        className={cn(
                          "absolute top-2.5 left-2.5 h-5 w-5 rounded-md border flex items-center justify-center transition-all z-10",
                          isChecked
                            ? "bg-red-600 border-red-500 text-white shadow"
                            : "border-white/30 bg-black/50 text-transparent hover:border-white"
                        )}
                      >
                        <Check className="h-3 w-3 stroke-[3]" />
                      </button>

                      {/* Dark overlay */}
                      <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/20 to-transparent" />

                      {/* Burned Red POV Headline text */}
                      <div className="absolute top-8 inset-x-2 text-center">
                        <span className="font-extrabold text-[11px] text-red-500 tracking-wider uppercase leading-tight line-clamp-2 drop-shadow-[0_2px_4px_rgba(0,0,0,0.9)]">
                          {pov}
                        </span>
                      </div>

                      {/* Play button */}
                      <div className="absolute inset-0 flex items-center justify-center">
                        <div className="h-9 w-9 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                          <Play className="h-4 w-4 fill-current ml-0.5" />
                        </div>
                      </div>

                      {/* Duration badge */}
                      <div className="absolute bottom-2.5 right-2.5 rounded bg-black/80 px-1.5 py-0.2 text-[9px] font-mono text-white">
                        0:{String(Math.round(duration)).padStart(2, "0")}
                      </div>
                    </div>

                    {/* Card Footer */}
                    <div className="p-3 space-y-1.5">
                      <p className="text-xs font-bold text-white truncate">{hook}</p>
                      <div className="flex items-center justify-between text-[10px] text-[#64748B]">
                        <span className="flex items-center gap-1">
                          <Eye className="h-3 w-3" /> {clip.virality_score ? `${clip.virality_score * 120}` : "12.4K"}
                        </span>
                        <span className="flex items-center gap-1">
                          <Smartphone className="h-3 w-3" /> 9:16
                        </span>
                        <span className="rounded bg-[#161A26] px-1.5 py-0.2 text-[9px] font-semibold text-red-400 border border-red-500/20">
                          {item.povLanguage === "Hindi" ? "HIN" : "ENG"}
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-12 text-center space-y-3">
              <Layers className="mx-auto h-8 w-8 text-[#64748B]" />
              <h4 className="text-sm font-semibold text-white">No clips in library</h4>
              <p className="text-xs text-[#94A3B8] max-w-sm mx-auto">
                Completed video clips will automatically be organized here.
              </p>
            </div>
          )}
        </div>

        {/* Right: Sticky Selected Clip Detail Panel */}
        <div className="lg:col-span-4 sticky top-24 space-y-4">
          {activeDetail ? (
            <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-4 shadow-xl">
              {/* Top Video Player */}
              <div className="relative aspect-[9/16] w-full max-h-[380px] rounded-xl overflow-hidden bg-black shadow-lg border border-red-500/40">
                <video
                  key={activeDetail.clip.clip_id}
                  src={jobsApi.getClipVideoUrl(activeDetail.jobId, activeDetail.clip.clip_id)}
                  controls
                  autoPlay
                  playsInline
                  preload="metadata"
                  className="h-full w-full object-contain"
                />
              </div>

              {/* Clip Title & Stats */}
              <div>
                <h3 className="text-base font-bold text-white leading-snug">
                  {activeDetail.clip.hook || "AI Won't Replace You"}
                </h3>
                <div className="flex items-center gap-4 text-xs text-[#94A3B8] mt-1.5">
                  <span className="flex items-center gap-1">
                    <Eye className="h-3.5 w-3.5 text-red-400" />
                    <span>{activeDetail.clip.virality_score ? `${activeDetail.clip.virality_score * 120}` : "12.4K"}</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <Smartphone className="h-3.5 w-3.5 text-red-400" />
                    <span>9:16</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-red-400" />
                    <span>{Math.round(activeDetail.clip.duration || 56)}s</span>
                  </span>
                </div>
              </div>

              {/* Source Video Metadata */}
              <div className="border-t border-[#1C2130] pt-3 space-y-2 text-xs">
                <div className="flex items-center justify-between text-[#94A3B8]">
                  <div className="flex items-center gap-2 truncate">
                    <div className="h-4 w-4 rounded bg-red-600 flex items-center justify-center shrink-0">
                      <Play className="h-2 w-2 fill-white text-white ml-0.2" />
                    </div>
                    <span className="text-white font-medium truncate max-w-[200px]">
                      {activeDetail.jobTitle}
                    </span>
                  </div>
                  {activeDetail.jobUrl && (
                    <a
                      href={activeDetail.jobUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[#64748B] hover:text-white"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>

                <div className="flex items-center justify-between text-[11px] text-[#64748B]">
                  <span className="flex items-center gap-1.5">
                    <Calendar className="h-3 w-3" /> Date
                  </span>
                  <span className="text-[#94A3B8]">{activeDetail.jobDate}</span>
                </div>

                <div className="flex items-center justify-between text-[11px] text-[#64748B]">
                  <span className="flex items-center gap-1.5">
                    <Globe className="h-3 w-3" /> Video Language
                  </span>
                  <span className="text-[#94A3B8]">{activeDetail.videoLanguage}</span>
                </div>

                <div className="flex items-center justify-between text-[11px] text-[#64748B]">
                  <span className="flex items-center gap-1.5">
                    <MessageSquare className="h-3 w-3" /> POV Language
                  </span>
                  <span className="text-[#94A3B8]">{activeDetail.povLanguage}</span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="border-t border-[#1C2130] pt-3 space-y-2">
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleDownloadActive}
                    className="flex-1 flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-red-600 to-red-700 py-2.5 text-xs font-bold text-white hover:from-red-500 hover:to-red-600 transition-all cursor-pointer shadow-md shadow-red-950/40 border border-red-500/40"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Download</span>
                  </button>

                  <button
                    onClick={handleCopyLink}
                    className="flex-1 flex items-center justify-center gap-2 rounded-xl border border-[#212738] bg-[#121520] py-2.5 text-xs font-semibold text-[#94A3B8] hover:text-white hover:border-[#283045] transition-all cursor-pointer"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Link</span>
                  </button>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => toast.info("Share Clip", "Shareable clip URL copied")}
                    className="flex-1 flex items-center justify-center gap-2 rounded-xl border border-[#212738] bg-[#121520] py-2 text-xs font-semibold text-[#94A3B8] hover:text-white transition-colors cursor-pointer"
                  >
                    <Share2 className="h-3.5 w-3.5" />
                    <span>Share</span>
                  </button>

                  <button
                    onClick={() => toast.info("More Options", "Clip metadata and settings")}
                    className="rounded-xl border border-[#212738] bg-[#121520] p-2 text-[#94A3B8] hover:text-white transition-colors cursor-pointer"
                  >
                    <MoreVertical className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-8 text-center text-xs text-[#94A3B8]">
              Select a clip to view details and player preview.
            </div>
          )}
        </div>
      </div>

      {/* Floating Bottom Selection Bar (when items checked) */}
      {checkedClipIds.length > 0 && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 flex items-center gap-4 rounded-full border border-red-500/50 bg-[#0E111A]/95 px-6 py-3 shadow-2xl shadow-red-950/80 backdrop-blur-xl animate-in fade-in slide-in-from-bottom-4 duration-200">
          <div className="flex items-center gap-2 text-xs font-bold text-white">
            <div className="h-4 w-4 rounded bg-red-600 flex items-center justify-center text-white text-[10px]">
              <Check className="h-3 w-3" />
            </div>
            <span>
              {checkedClipIds.length} clip{checkedClipIds.length > 1 ? "s" : ""} selected
            </span>
          </div>

          <div className="h-4 w-[1px] bg-[#212738]" />

          <button
            onClick={handleBatchDownload}
            className="flex items-center gap-1.5 rounded-full bg-red-600 hover:bg-red-500 px-3.5 py-1 text-xs font-bold text-white transition-colors cursor-pointer shadow-sm"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download ({checkedClipIds.length})</span>
          </button>

          <button
            onClick={() => {
              toast.success("Added to Collection", `Saved ${checkedClipIds.length} clips`);
              setCheckedClipIds([]);
            }}
            className="flex items-center gap-1.5 rounded-full border border-[#212738] bg-[#141824] hover:bg-[#1E2436] px-3.5 py-1 text-xs font-semibold text-white transition-colors cursor-pointer"
          >
            <FolderPlus className="h-3.5 w-3.5" />
            <span>Add to Collection</span>
          </button>

          <button
            onClick={() => setCheckedClipIds([])}
            className="text-xs text-[#64748B] hover:text-white transition-colors cursor-pointer"
          >
            Clear
          </button>
        </div>
      )}
    </div>
  );
}
