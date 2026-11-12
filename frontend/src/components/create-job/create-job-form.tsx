"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import {
  Play,
  Upload,
  Link2,
  Globe,
  MessageSquare,
  Sparkles,
  Info,
  Minus,
  Plus,
  Check,
  X,
  Download,
  FileText,
  Scissors,
  Loader2,
  Film,
} from "lucide-react";
import { jobsApi } from "@/lib/api/jobs";
import { toast } from "@/stores/use-toast";
import { cn, extractYouTubeId } from "@/lib/utils";

export function CreateJobForm() {
  const router = useRouter();

  // Mode: "youtube" | "upload"
  const [inputMode, setInputMode] = React.useState<"youtube" | "upload">("youtube");

  // Form State
  const [youtubeUrl, setYoutubeUrl] = React.useState("");
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [clipCount, setClipCount] = React.useState(5);
  const [videoLanguage, setVideoLanguage] = React.useState("en");
  const [povLanguage, setPovLanguage] = React.useState("hi");

  // Drag and Drop & Upload State
  const [isDragging, setIsDragging] = React.useState(false);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [uploadProgress, setUploadProgress] = React.useState(0);
  const fileInputRef = React.useRef<HTMLInputElement | null>(null);

  const handleFileDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setSelectedFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (inputMode === "youtube" && !youtubeUrl.trim()) {
      toast.error("Missing URL", "Please enter a valid YouTube video URL.");
      return;
    }

    if (inputMode === "upload" && !selectedFile) {
      toast.error("Missing File", "Please choose or drop a video file to upload.");
      return;
    }

    setIsSubmitting(true);
    try {
      if (inputMode === "youtube") {
        const newJob = await jobsApi.submitJobUrl({
          source_url: youtubeUrl.trim(),
          target_clip_count: clipCount,
          video_language: videoLanguage,
          copy_language: povLanguage,
        });
        toast.success("Job Created!", `Tracking job ${newJob.id}`);
        router.push("/active-jobs");
      } else if (selectedFile) {
        const newJob = await jobsApi.uploadJobFile(selectedFile, {
          target_clip_count: clipCount,
          video_language: videoLanguage,
          copy_language: povLanguage,
          onProgress: (pct) => setUploadProgress(pct),
        });
        toast.success("File Uploaded!", `Tracking job ${newJob.id}`);
        router.push("/active-jobs");
      }
    } catch (err: any) {
      toast.error("Creation Failed", err.message || "Failed to create clipping job.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const getVideoLanguageLabel = (val: string) => {
    switch (val) {
      case "en":
        return "English";
      case "hi":
        return "Hindi";
      case "es":
        return "Spanish";
      case "auto":
        return "Auto-Detect";
      default:
        return val;
    }
  };

  const getPovLanguageLabel = (val: string) => {
    switch (val) {
      case "hi":
        return "Hindi";
      case "en":
        return "English";
      case "es":
        return "Spanish";
      case "none":
        return "None";
      default:
        return val;
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-16">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
          Create Clipping <span className="text-red-500">Job</span>
        </h1>
        <p className="mt-1 text-xs sm:text-sm text-[#94A3B8]">
          Give a YouTube link or upload a video, and Julius will automatically create viral short clips with transcripts, POVs, and subtitles.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Configuration Form */}
        <form onSubmit={handleSubmit} className="lg:col-span-8 space-y-6">
          {/* STEP 1: Add Video */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 sm:p-6 space-y-4">
            <div className="flex items-center gap-2.5">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-red-600/20 text-red-400 border border-red-500/40 text-[11px] font-bold">
                1
              </span>
              <h3 className="text-sm font-bold text-white">Add Video</h3>
            </div>

            {/* Toggle Tabs: YouTube Link vs Upload Video */}
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setInputMode("youtube")}
                className={cn(
                  "flex items-center justify-center gap-2.5 rounded-xl border py-3 px-4 text-xs font-semibold transition-all duration-150 cursor-pointer",
                  inputMode === "youtube"
                    ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
                    : "border-[#1A1F2E] bg-[#121520] text-[#94A3B8] hover:text-white hover:border-[#283045]"
                )}
              >
                <div className="flex h-5 w-5 items-center justify-center rounded-md bg-red-600 text-white">
                  <Play className="h-2.5 w-2.5 fill-current ml-0.5" />
                </div>
                <div className="text-left">
                  <div className="font-bold">YouTube Link</div>
                  <div className="text-[10px] text-[#94A3B8] font-normal">Paste a YouTube video URL</div>
                </div>
              </button>

              <button
                type="button"
                onClick={() => setInputMode("upload")}
                className={cn(
                  "flex items-center justify-center gap-2.5 rounded-xl border py-3 px-4 text-xs font-semibold transition-all duration-150 cursor-pointer",
                  inputMode === "upload"
                    ? "border-red-500/60 bg-red-500/10 text-white shadow-sm"
                    : "border-[#1A1F2E] bg-[#121520] text-[#94A3B8] hover:text-white hover:border-[#283045]"
                )}
              >
                <div className="flex h-5 w-5 items-center justify-center rounded-md bg-[#1E2436] text-[#94A3B8]">
                  <Upload className="h-3 w-3" />
                </div>
                <div className="text-left">
                  <div className="font-bold">Upload Video</div>
                  <div className="text-[10px] text-[#94A3B8] font-normal">Select a video file (MP4, MOV, MKV)</div>
                </div>
              </button>
            </div>

            {/* YouTube Link Input */}
            {inputMode === "youtube" && (
              <div className="space-y-1.5 pt-2">
                <label className="block text-xs font-medium text-[#94A3B8]">
                  YouTube URL
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#64748B]">
                    <Link2 className="h-4 w-4" />
                  </div>
                  <input
                    type="url"
                    value={youtubeUrl}
                    onChange={(e) => setYoutubeUrl(e.target.value)}
                    placeholder="https://www.youtube.com/watch?v=dQw4w9WgXcQ"
                    className="w-full rounded-xl border border-[#1E2436] bg-[#0A0C14] pl-10 pr-10 py-3 text-sm text-white placeholder-[#475569] focus:border-red-500 focus:outline-none focus:ring-1 focus:ring-red-500/40 transition-colors"
                  />
                  {youtubeUrl && (
                    <button
                      type="button"
                      onClick={() => setYoutubeUrl("")}
                      className="absolute inset-y-0 right-0 pr-3 flex items-center text-[#64748B] hover:text-white cursor-pointer"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* File Upload Drag & Drop Area */}
            {inputMode === "upload" && (
              <div className="pt-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="video/mp4,video/quicktime,video/x-matroska,video/webm"
                  onChange={handleFileSelect}
                  className="hidden"
                />

                {!selectedFile ? (
                  <div
                    onDragOver={(e) => {
                      e.preventDefault();
                      setIsDragging(true);
                    }}
                    onDragLeave={() => setIsDragging(false)}
                    onDrop={handleFileDrop}
                    onClick={() => fileInputRef.current?.click()}
                    className={cn(
                      "flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all duration-150",
                      isDragging
                        ? "border-red-500 bg-red-500/10"
                        : "border-[#1E2436] bg-[#0A0C14] hover:border-red-500/50 hover:bg-[#0D101C]"
                    )}
                  >
                    <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-red-600/10 text-red-500 border border-red-500/20 mb-3">
                      <Upload className="h-6 w-6" />
                    </div>
                    <p className="text-sm font-semibold text-white">
                      Click to upload or drag & drop video
                    </p>
                    <p className="text-xs text-[#64748B] mt-1">
                      MP4, MOV, MKV or WebM up to 2GB
                    </p>
                  </div>
                ) : (
                  <div className="flex items-center justify-between rounded-xl border border-red-500/40 bg-red-500/5 p-4">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-red-600/20 text-red-400 border border-red-500/30">
                        <Film className="h-5 w-5" />
                      </div>
                      <div>
                        <div className="text-sm font-bold text-white max-w-xs truncate">
                          {selectedFile.name}
                        </div>
                        <div className="text-xs text-[#94A3B8]">
                          {(selectedFile.size / (1024 * 1024)).toFixed(1)} MB
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedFile(null)}
                      className="p-1 text-[#64748B] hover:text-white cursor-pointer rounded-lg hover:bg-[#1E2436]"
                    >
                      <X className="h-5 w-5" />
                    </button>
                  </div>
                )}

                {uploadProgress > 0 && uploadProgress < 100 && (
                  <div className="mt-3 space-y-1">
                    <div className="flex justify-between text-xs text-[#94A3B8]">
                      <span>Uploading video...</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-[#1E2436] overflow-hidden">
                      <div
                        className="h-full bg-red-500 transition-all duration-200"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* STEP 2 & 3: Settings Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* STEP 2: Clip Settings (Stepper) */}
            <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-4">
              <div className="flex items-center gap-2.5">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-red-600/20 text-red-400 border border-red-500/40 text-[11px] font-bold">
                  2
                </span>
                <h3 className="text-sm font-bold text-white">Clip Settings</h3>
              </div>

              <div>
                <label className="block text-xs text-[#94A3B8] mb-2 font-medium">
                  Number of Clips
                </label>
                <div className="flex items-center justify-between rounded-xl border border-[#1E2436] bg-[#0A0C14] px-4 py-2.5">
                  <button
                    type="button"
                    onClick={() => setClipCount(Math.max(1, clipCount - 1))}
                    disabled={clipCount <= 1}
                    className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#1E2436] bg-[#121520] text-[#94A3B8] hover:text-white hover:border-[#283045] disabled:opacity-40 cursor-pointer transition-colors"
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  <span className="text-base font-bold text-white font-mono">
                    {clipCount}
                  </span>
                  <button
                    type="button"
                    onClick={() => setClipCount(Math.min(10, clipCount + 1))}
                    disabled={clipCount >= 10}
                    className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#1E2436] bg-[#121520] text-[#94A3B8] hover:text-white hover:border-[#283045] disabled:opacity-40 cursor-pointer transition-colors"
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>

            {/* STEP 3: Languages Dropdowns */}
            <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-4">
              <div className="flex items-center gap-2.5">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-red-600/20 text-red-400 border border-red-500/40 text-[11px] font-bold">
                  3
                </span>
                <h3 className="text-sm font-bold text-white">Languages</h3>
              </div>

              <div className="grid grid-cols-2 gap-3">
                {/* Video Language */}
                <div className="space-y-1.5">
                  <label className="flex items-center gap-1 text-[11px] text-[#94A3B8] font-medium">
                    <span>Video Language</span>
                    <Info className="h-3 w-3 text-[#64748B]" />
                  </label>
                  <div className="relative">
                    <select
                      value={videoLanguage}
                      onChange={(e) => setVideoLanguage(e.target.value)}
                      className="w-full appearance-none rounded-xl border border-[#1E2436] bg-[#0A0C14] pl-3 pr-8 py-2.5 text-xs text-white focus:border-red-500 focus:outline-none transition-colors cursor-pointer"
                    >
                      <option value="en">English</option>
                      <option value="hi">Hindi</option>
                      <option value="es">Spanish</option>
                      <option value="auto">Auto-Detect</option>
                    </select>
                    <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-[#64748B]">
                      <Globe className="h-3 w-3" />
                    </div>
                  </div>
                </div>

                {/* POV Language */}
                <div className="space-y-1.5">
                  <label className="flex items-center gap-1 text-[11px] text-[#94A3B8] font-medium">
                    <span>POV Language</span>
                    <Info className="h-3 w-3 text-[#64748B]" />
                  </label>
                  <div className="relative">
                    <select
                      value={povLanguage}
                      onChange={(e) => setPovLanguage(e.target.value)}
                      className="w-full appearance-none rounded-xl border border-[#1E2436] bg-[#0A0C14] pl-3 pr-8 py-2.5 text-xs text-white focus:border-red-500 focus:outline-none transition-colors cursor-pointer"
                    >
                      <option value="hi">Hindi</option>
                      <option value="en">English</option>
                      <option value="es">Spanish</option>
                      <option value="none">None</option>
                    </select>
                    <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-[#64748B]">
                      <MessageSquare className="h-3 w-3" />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* What Happens Next? Process Timeline */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-3">
            <h4 className="text-xs font-semibold text-[#94A3B8]">What happens next?</h4>
            <div className="grid grid-cols-4 gap-2 pt-1">
              <div className="flex flex-col items-center text-center p-2 rounded-xl bg-[#0A0C14] border border-[#1E2436]/60">
                <Download className="h-4 w-4 text-red-400 mb-1" />
                <span className="text-[11px] font-bold text-white">Download</span>
                <span className="text-[9px] text-[#64748B]">Video & Audio (yt-dlp)</span>
              </div>
              <div className="flex flex-col items-center text-center p-2 rounded-xl bg-[#0A0C14] border border-[#1E2436]/60">
                <FileText className="h-4 w-4 text-red-400 mb-1" />
                <span className="text-[11px] font-bold text-white">Transcribe</span>
                <span className="text-[9px] text-[#64748B]">Word-level timestamps</span>
              </div>
              <div className="flex flex-col items-center text-center p-2 rounded-xl bg-[#0A0C14] border border-[#1E2436]/60">
                <Sparkles className="h-4 w-4 text-red-400 mb-1" />
                <span className="text-[11px] font-bold text-white">Analyze</span>
                <span className="text-[9px] text-[#64748B]">Find best moments (LLM)</span>
              </div>
              <div className="flex flex-col items-center text-center p-2 rounded-xl bg-[#0A0C14] border border-[#1E2436]/60">
                <Scissors className="h-4 w-4 text-red-400 mb-1" />
                <span className="text-[11px] font-bold text-white">Render</span>
                <span className="text-[9px] text-[#64748B]">Generate clips (FFmpeg)</span>
              </div>
            </div>
          </div>

          {/* Big Crimson Red Submit Button */}
          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-red-600 via-red-500 to-red-600 py-3.5 px-6 text-sm font-bold text-white shadow-lg shadow-red-950/40 hover:brightness-110 active:scale-[0.99] transition-all duration-150 cursor-pointer disabled:opacity-50"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Creating Job...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 fill-current" />
                <span>Create Job</span>
              </>
            )}
          </button>
        </form>

        {/* Right Column: Sticky Job Summary */}
        <div className="lg:col-span-4 sticky top-24 space-y-4">
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 space-y-4 shadow-xl">
            {/* Header */}
            <div className="flex items-center gap-2 border-b border-[#1E2436] pb-3">
              <Film className="h-4 w-4 text-red-400" />
              <h3 className="text-sm font-bold text-white">Job Summary</h3>
            </div>

            {/* Summary Metadata List */}
            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-[#64748B] flex items-center gap-1.5">
                  <Link2 className="h-3 w-3" /> Source
                </span>
                <span className="font-semibold text-white">
                  {inputMode === "youtube"
                    ? "YouTube Link"
                    : selectedFile
                    ? selectedFile.name.slice(0, 15) + "..."
                    : "File Upload"}
                </span>
              </div>

              <div className="flex items-center justify-between">
                <span className="text-[#64748B] flex items-center gap-1.5">
                  <Scissors className="h-3 w-3" /> Number of Clips
                </span>
                <span className="font-semibold text-white">{clipCount}</span>
              </div>

              <div className="flex items-center justify-between">
                <span className="text-[#64748B] flex items-center gap-1.5">
                  <Globe className="h-3 w-3" /> Video Language
                </span>
                <span className="font-semibold text-white">
                  {getVideoLanguageLabel(videoLanguage)}
                </span>
              </div>

              <div className="flex items-center justify-between">
                <span className="text-[#64748B] flex items-center gap-1.5">
                  <MessageSquare className="h-3 w-3" /> POV Language
                </span>
                <span className="font-semibold text-white">
                  {getPovLanguageLabel(povLanguage)}
                </span>
              </div>
            </div>

            {/* 3D Vertical Clip Mockup Preview */}
            <div className="relative pt-2 flex justify-center">
              <div className="relative aspect-[9/16] w-40 rounded-xl border-2 border-red-500/80 shadow-lg shadow-red-950/50 overflow-hidden bg-[#0A0C14] group flex items-center justify-center">
                {(() => {
                  const ytId = extractYouTubeId(youtubeUrl);
                  const previewThumb = ytId ? `https://img.youtube.com/vi/${ytId}/hqdefault.jpg` : null;
                  if (previewThumb) {
                    return (
                      <>
                        <img
                          src={previewThumb}
                          alt="Video thumbnail"
                          className="h-full w-full object-cover brightness-85"
                        />
                        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/40" />
                        <div className="absolute inset-0 flex items-center justify-center">
                          <div className="h-9 w-9 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-lg">
                            <Play className="h-4 w-4 fill-current ml-0.5" />
                          </div>
                        </div>
                        <div className="absolute bottom-2 right-2 rounded bg-black/80 px-1.5 py-0.5 text-[9px] font-mono text-white">
                          9:16
                        </div>
                      </>
                    );
                  }
                  return (
                    <div className="flex flex-col items-center justify-center p-4 text-center space-y-2">
                      <div className="h-10 w-10 rounded-full bg-red-600/20 text-red-500 border border-red-500/30 flex items-center justify-center">
                        <Film className="h-5 w-5" />
                      </div>
                      <span className="text-[10px] text-[#94A3B8] font-medium leading-tight">
                        {inputMode === "youtube" ? "Paste URL to preview" : "Select video to preview"}
                      </span>
                    </div>
                  );
                })()}
              </div>
            </div>

            {/* Feature Checklist */}
            <div className="border-t border-[#1E2436] pt-3 space-y-1.5 text-xs text-[#94A3B8]">
              <div className="flex items-center gap-2">
                <Check className="h-3.5 w-3.5 text-red-500" />
                <span>Subtitles burned in</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="h-3.5 w-3.5 text-red-500" />
                <span>POV added ({getPovLanguageLabel(povLanguage)})</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="h-3.5 w-3.5 text-red-500" />
                <span>Ready-to-post vertical clips (9:16)</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

