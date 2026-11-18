"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Layers,
  Search,
  Filter,
  Play,
  Download,
  Share2,
  Copy,
  ExternalLink,
  Calendar,
  Sparkles,
  Check,
  Grid,
  List,
  Trash2,
  FolderPlus,
  Eye,
  Smartphone,
  Clock,
  Globe,
  MessageSquare,
  Loader2,
} from "lucide-react";
import { LibraryClip } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";
import { SafeVideoPlayer } from "@/components/ui/safe-video-player";
import { cn, formatDuration, downloadClipFile } from "@/lib/utils";

export default function LibraryPage() {
  const { data: clips = [], isLoading, refetch } = useQuery({
    queryKey: ["libraryClips"],
    queryFn: () => jobsApi.getLibraryClips(),
  });

  const [searchQuery, setSearchQuery] = React.useState("");
  const [viewMode, setViewMode] = React.useState<"grid" | "list">("grid");
  const [povFilter, setPovFilter] = React.useState<"ALL" | "HIN" | "ENG">("ALL");
  const [sortBy, setSortBy] = React.useState<"newest" | "virality" | "duration">("newest");

  // Selection state
  const [selectedClipId, setSelectedClipId] = React.useState<string | null>(null);
  const [checkedClipIds, setCheckedClipIds] = React.useState<string[]>([]);
  const [detailBlobUrl, setDetailBlobUrl] = React.useState<string | null>(null);
  const [isDetailBuffering, setIsDetailBuffering] = React.useState<boolean>(true);
  const [detailBufferPercent, setDetailBufferPercent] = React.useState<number>(0);

  // Automatically select the first clip once data loads
  React.useEffect(() => {
    if (clips.length > 0 && !selectedClipId) {
      setSelectedClipId(clips[0].clip_id);
    }
  }, [clips, selectedClipId]);

  // Filter & Sort clips
  const filteredClips = React.useMemo(() => {
    let list = [...clips];

    // Search filter
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      list = list.filter((item) => {
        const matchHook = item.hook?.toLowerCase().includes(q);
        const matchPov =
          item.pov_hi?.toLowerCase().includes(q) ||
          item.pov_en?.toLowerCase().includes(q);
        const matchJob = item.job_title?.toLowerCase().includes(q);
        return matchHook || matchPov || matchJob;
      });
    }

    // Language / POV filter
    if (povFilter === "HIN") {
      list = list.filter((item) => item.copy_language === "hi" || item.pov_hi);
    } else if (povFilter === "ENG") {
      list = list.filter((item) => item.copy_language === "en" || !item.pov_hi);
    }

    // Sorting
    if (sortBy === "virality") {
      list.sort((a, b) => (b.virality_score || 0) - (a.virality_score || 0));
    } else if (sortBy === "duration") {
      list.sort((a, b) => (b.duration || 0) - (a.duration || 0));
    } else {
      // Newest
      list.sort(
        (a, b) =>
          new Date(b.job_created_at).getTime() - new Date(a.job_created_at).getTime()
      );
    }

    return list;
  }, [clips, searchQuery, povFilter, sortBy]);

  // Counts for pills
  const counts = React.useMemo(() => {
    return {
      all: clips.length,
      hindi: clips.filter((c) => c.copy_language === "hi" || c.pov_hi).length,
      english: clips.filter((c) => c.copy_language === "en" || !c.pov_hi).length,
    };
  }, [clips]);

  // Active currently selected clip for the right sticky panel
  const activeDetail = React.useMemo(() => {
    return clips.find((c) => c.clip_id === selectedClipId) || clips[0] || null;
  }, [clips, selectedClipId]);

  const toggleCheck = (clipId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setCheckedClipIds((prev) =>
      prev.includes(clipId) ? prev.filter((id) => id !== clipId) : [...prev, clipId]
    );
  };

  const handleCopyLink = () => {
    if (!activeDetail) return;
    const url = jobsApi.getClipVideoUrl(activeDetail.job_id, activeDetail.clip_id);
    navigator.clipboard.writeText(url);
    toast.info("Link Copied", "Video stream link copied to clipboard");
  };

  const handleDownloadActive = () => {
    if (!activeDetail) return;
    const targetUrl = detailBlobUrl || jobsApi.getClipVideoUrl(activeDetail.job_id, activeDetail.clip_id, true);
    downloadClipFile(targetUrl, `${activeDetail.clip_id}.mp4`);
    toast.success("Download Started", activeDetail.hook || "MP4 video clip");
  };

  const handleDownloadSelected = async () => {
    if (checkedClipIds.length === 0) return;
    toast.info("Batch Download", `Downloading ${checkedClipIds.length} clips...`);
    for (const clipId of checkedClipIds) {
      const clipItem = clips.find((c) => c.clip_id === clipId);
      if (!clipItem) continue;
      await downloadClipFile(
        jobsApi.getClipVideoUrl(clipItem.job_id, clipItem.clip_id, true),
        `${clipItem.clip_id}.mp4`
      );
      await new Promise((r) => setTimeout(r, 400));
    }
    toast.success("Done", `Saved ${checkedClipIds.length} clips to your device.`);
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-24">
      {/* Page Header */}
      <div className="space-y-1">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-2.5">
          <Layers className="h-6 w-6 text-red-500" />
          <span>Clip <span className="text-red-500">Library</span></span>
        </h1>
        <p className="text-xs sm:text-sm text-[#94A3B8]">
          All your generated clips in one place. Browse, preview, download, and manage your content.
        </p>
      </div>

      {/* Top Search & Layout Controls Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        {/* Search Input */}
        <div className="relative flex-1 max-w-lg">
          <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#64748B]">
            <Search className="h-4 w-4" />
          </div>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search clips by hook, title, topic, or keywords..."
            className="w-full rounded-xl border border-[#1A1F2E] bg-[#0E111A] pl-10 pr-4 py-2.5 text-xs text-white placeholder-[#64748B] focus:border-red-500 focus:outline-none transition-colors"
          />
        </div>

        {/* View Mode Toggle */}
        <div className="flex items-center gap-2 self-end sm:self-auto">
          <div className="flex items-center rounded-xl border border-[#1A1F2E] bg-[#0E111A] p-1">
            <button
              onClick={() => setViewMode("grid")}
              className={cn(
                "p-1.5 rounded-lg transition-colors cursor-pointer",
                viewMode === "grid"
                  ? "bg-red-600 text-white shadow-sm"
                  : "text-[#64748B] hover:text-white"
              )}
            >
              <Grid className="h-4 w-4" />
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={cn(
                "p-1.5 rounded-lg transition-colors cursor-pointer",
                viewMode === "list"
                  ? "bg-red-600 text-white shadow-sm"
                  : "text-[#64748B] hover:text-white"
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
          All Clips ({counts.all})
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
          Hindi POV ({counts.hindi})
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
          English POV ({counts.english})
        </button>

        <div className="ml-auto flex items-center gap-2">
          <span className="text-[11px] text-[#64748B]">Sort:</span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as any)}
            className="rounded-xl border border-[#212738] bg-[#0E111A] px-2.5 py-1 text-xs text-white appearance-none cursor-pointer focus:border-red-500 focus:outline-none"
          >
            <option value="newest">Newest First</option>
            <option value="virality">Highest Virality</option>
            <option value="duration">Longest Duration</option>
          </select>
        </div>
      </div>

      {/* 2-Column Main Layout: Grid on Left, Sticky Detail on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left: Clips Grid */}
        <div className="lg:col-span-8">
          {isLoading ? (
            <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A]/50 p-16 text-center space-y-3">
              <Loader2 className="mx-auto h-8 w-8 animate-spin text-red-500" />
              <p className="text-xs text-[#94A3B8]">Loading your clips library...</p>
            </div>
          ) : filteredClips.length > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
              {filteredClips.map((item) => {
                const isSelected = selectedClipId === item.clip_id;
                const isChecked = checkedClipIds.includes(item.clip_id);
                const hook = item.hook || "Generated Short Clip";
                const pov = item.pov_hi || item.pov_en || hook;
                const duration = Math.round(item.duration || 30);

                return (
                  <div
                    key={item.clip_id}
                    onClick={() => setSelectedClipId(item.clip_id)}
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
                        src={jobsApi.getClipThumbnailUrl(item.job_id, item.clip_id)}
                        alt={hook}
                        className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-300"
                        onError={(e) => {
                          (e.target as HTMLElement).style.display = "none";
                        }}
                      />

                      {/* Top Checkbox */}
                      <button
                        type="button"
                        onClick={(e) => toggleCheck(item.clip_id, e)}
                        className={cn(
                          "absolute top-2.5 left-2.5 h-5 w-5 rounded-md border flex items-center justify-center transition-all z-10",
                          isChecked
                            ? "bg-red-600 border-red-500 text-white shadow-sm"
                            : "border-white/40 bg-black/50 text-transparent hover:border-white"
                        )}
                      >
                        <Check className="h-3 w-3 stroke-[3]" />
                      </button>

                      {/* Gradient Backdrop */}
                      <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/25 to-transparent" />


                      {/* Play Button Overlay */}
                      <div className="absolute inset-0 flex items-center justify-center">
                        <div className="h-9 w-9 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                          <Play className="h-4 w-4 fill-current ml-0.5" />
                        </div>
                      </div>

                      {/* Duration Badge */}
                      <div className="absolute bottom-2.5 right-2.5 rounded bg-black/85 px-1.5 py-0.5 text-[9px] font-mono text-white">
                        {formatDuration(duration)}
                      </div>
                    </div>

                    {/* Card Footer Info */}
                    <div className="p-3 space-y-1.5">
                      <h4 className="text-xs font-bold text-white truncate leading-snug">
                        {hook}
                      </h4>
                      <p className="text-[10px] text-[#64748B] truncate">
                        {item.job_title}
                      </p>
                      <div className="flex items-center justify-between pt-0.5 text-[10px] text-[#64748B]">
                        <span className="flex items-center gap-1 text-[#94A3B8]">
                          <Sparkles className="h-2.5 w-2.5 text-red-400" />
                          <span>Virality: {item.virality_score || 9}/10</span>
                        </span>
                        <span className="rounded bg-[#161A26] px-1.5 py-0.5 text-[9px] font-semibold text-red-400 border border-red-500/20">
                          {item.copy_language === "hi" ? "HIN" : "ENG"}
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-[#1A1F2E] bg-[#0E111A]/50 p-16 text-center space-y-3">
              <Layers className="mx-auto h-8 w-8 text-[#64748B]" />
              <h4 className="text-sm font-semibold text-white">No clips found</h4>
              <p className="text-xs text-[#94A3B8] max-w-sm mx-auto">
                {searchQuery
                  ? "No clips matched your search query. Try clearing the filter."
                  : "Completed video clips will automatically be organized here."}
              </p>
            </div>
          )}
        </div>

        {/* Right: Sticky Selected Clip Detail Panel */}
        <div className="lg:col-span-4 sticky top-24 space-y-4">
          {activeDetail ? (
            <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-4 shadow-xl">
              {/* Top Video Player */}
              <div className="relative aspect-[9/16] w-full max-h-[380px] rounded-xl overflow-hidden bg-black shadow-lg border border-red-500/40 flex items-center justify-center">
                <SafeVideoPlayer
                  key={activeDetail.clip_id}
                  src={jobsApi.getClipVideoUrl(activeDetail.job_id, activeDetail.clip_id)}
                  controls
                  autoPlay
                  playsInline
                  preload="metadata"
                  className="h-full w-full object-contain"
                  onBlobReady={(url) => {
                    setDetailBlobUrl(url);
                    setIsDetailBuffering(false);
                    setDetailBufferPercent(100);
                  }}
                  onLoadingChange={(loading) => setIsDetailBuffering(loading)}
                  onProgress={(pct) => setDetailBufferPercent(pct)}
                />
              </div>

              {/* Clip Title & Stats */}
              <div>
                <h3 className="text-base font-bold text-white leading-snug">
                  {activeDetail.hook || "Clip Preview"}
                </h3>
                <div className="flex items-center gap-4 text-xs text-[#94A3B8] mt-1.5">
                  <span className="flex items-center gap-1">
                    <Sparkles className="h-3.5 w-3.5 text-red-400" />
                    <span>Score: {activeDetail.virality_score || 9}/10</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <Smartphone className="h-3.5 w-3.5 text-red-400" />
                    <span>9:16</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-red-400" />
                    <span>{formatDuration(activeDetail.duration)}</span>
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
                    <span className="text-white font-medium truncate max-w-[200px]" title={activeDetail.job_title}>
                      {activeDetail.job_title}
                    </span>
                  </div>
                  {activeDetail.job_url && (
                    <a
                      href={activeDetail.job_url}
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
                  <span className="text-[#94A3B8]">
                    {new Date(activeDetail.job_created_at).toLocaleDateString("en-US", {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </span>
                </div>

                <div className="flex items-center justify-between text-[11px] text-[#64748B]">
                  <span className="flex items-center gap-1.5">
                    <Globe className="h-3 w-3" /> Video Language
                  </span>
                  <span className="text-white font-medium capitalize">
                    {activeDetail.video_language}
                  </span>
                </div>

                <div className="flex items-center justify-between text-[11px] text-[#64748B]">
                  <span className="flex items-center gap-1.5">
                    <MessageSquare className="h-3 w-3" /> POV Language
                  </span>
                  <span className="text-red-400 font-medium">
                    {activeDetail.copy_language === "hi" ? "Hindi" : "English"}
                  </span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="space-y-2 pt-2">
                <div className="grid grid-cols-2 gap-2">
                  <button
                    disabled={isDetailBuffering && !detailBlobUrl}
                    onClick={handleDownloadActive}
                    className={`relative overflow-hidden flex items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs font-bold transition-all ${
                      isDetailBuffering && !detailBlobUrl
                        ? "bg-[#161B26] text-[#64748B] border border-[#232B3E] cursor-not-allowed opacity-90"
                        : "bg-gradient-to-r from-red-600 to-red-500 text-white shadow-md shadow-red-950/40 hover:brightness-110 cursor-pointer"
                    }`}
                  >
                    {/* Live buffer progress bar background inside button */}
                    {isDetailBuffering && detailBufferPercent > 0 && (
                      <div
                        className="absolute inset-0 bg-red-600/25 transition-all duration-150 pointer-events-none"
                        style={{ width: `${detailBufferPercent}%` }}
                      />
                    )}

                    {isDetailBuffering && !detailBlobUrl ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-red-500 z-10" />
                        <span className="z-10">
                          {detailBufferPercent > 0 ? `Buffering ${detailBufferPercent}%...` : "Buffering Clip..."}
                        </span>
                      </>
                    ) : (
                      <>
                        <Download className="h-3.5 w-3.5 z-10" />
                        <span className="z-10">Download MP4</span>
                      </>
                    )}
                  </button>

                  <button
                    onClick={handleCopyLink}
                    className="flex items-center justify-center gap-1.5 rounded-xl border border-[#212738] bg-[#121520] py-2.5 text-xs font-semibold text-[#94A3B8] hover:text-white hover:border-red-500/40 transition-colors cursor-pointer"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Link</span>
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

      {/* Floating Bottom Selection Bar */}
      {checkedClipIds.length > 0 && (
        <div className="fixed bottom-6 inset-x-0 z-30 flex justify-center px-4 animate-in fade-in slide-in-from-bottom-4 duration-200">
          <div className="flex items-center gap-4 rounded-2xl border border-red-500/50 bg-[#0E111A]/95 backdrop-blur-xl px-5 py-3 shadow-2xl shadow-red-950/50 text-xs">
            <div className="flex items-center gap-2 text-white font-semibold">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-red-600 text-[10px]">
                {checkedClipIds.length}
              </span>
              <span>{checkedClipIds.length} clip{checkedClipIds.length > 1 ? "s" : ""} selected</span>
            </div>

            <div className="h-4 w-px bg-[#262D42]" />

            <div className="flex items-center gap-2">
              <button
                onClick={handleDownloadSelected}
                className="flex items-center gap-1.5 rounded-xl bg-red-600 px-3.5 py-1.5 font-bold text-white hover:bg-red-500 transition-colors cursor-pointer"
              >
                <Download className="h-3.5 w-3.5" />
                <span>Download ({checkedClipIds.length})</span>
              </button>

              <button
                onClick={() => setCheckedClipIds([])}
                className="flex items-center gap-1.5 rounded-xl border border-[#212738] bg-[#121520] px-3 py-1.5 text-[#94A3B8] hover:text-white transition-colors cursor-pointer"
              >
                Clear
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
