"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  UploadCloud,
  Globe,
  FileVideo,
  X,
  ArrowRight,
  AlertCircle,
  CheckCircle2,
  Sparkles,
  Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Progress } from "@/components/ui/progress";
import { jobsApi } from "@/lib/api/jobs";
import { formatBytes } from "@/lib/utils";
import { toast } from "@/stores/use-toast";

const urlSchema = z.object({
  source_url: z
    .string()
    .url("Please enter a valid HTTP or HTTPS video URL")
    .refine(
      (url) => !url.includes("localhost") && !url.includes("127.0.0.1"),
      "Localhost URLs are prohibited for SSRF protection"
    ),
  priority: z.number(),
});

type UrlFormValues = z.infer<typeof urlSchema>;

const formatDurationLabel = (seconds: number): string => {
  if (seconds <= 0) return "0s";
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return secs > 0 ? `${mins}m ${secs}s` : `${mins}m`;
};

export default function NewProjectPage() {
  const router = useRouter();

  // Tab State
  const [activeTab, setActiveTab] = React.useState("upload");

  // AI Clip & Ingestion Parameters
  const [videoLanguage, setVideoLanguage] = React.useState<string>("auto");
  const [targetClipCount, setTargetClipCount] = React.useState<number>(5);
  const [minDuration, setMinDuration] = React.useState<number>(30);
  const [maxDuration, setMaxDuration] = React.useState<number>(60);
  const [copyLanguage, setCopyLanguage] = React.useState<string>("en");

  // Local File Upload State
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = React.useState<number>(0);
  const [isUploading, setIsUploading] = React.useState(false);
  const [uploadError, setUploadError] = React.useState<string | null>(null);
  const abortControllerRef = React.useRef<AbortController | null>(null);

  // Drag and drop state
  const [isDragging, setIsDragging] = React.useState(false);

  // URL Form
  const {
    register,
    handleSubmit,
    formState: { errors: urlErrors, isSubmitting: isSubmittingUrl },
  } = useForm<UrlFormValues>({
    resolver: zodResolver(urlSchema),
    defaultValues: {
      source_url: "",
      priority: 0,
    },
  });

  const handleFileDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    setUploadError(null);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      validateAndSetFile(file);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setUploadError(null);
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const validateAndSetFile = (file: File) => {
    const validExtensions = [".mp4", ".mov", ".mkv", ".webm"];
    const ext = "." + file.name.split(".").pop()?.toLowerCase();

    if (!validExtensions.includes(ext)) {
      setUploadError(`Unsupported format: ${ext}. Supported: MP4, MOV, MKV, WEBM.`);
      return;
    }

    if (file.size > 500 * 1024 * 1024) {
      setUploadError("File size exceeds 500MB maximum upload limit.");
      return;
    }

    setSelectedFile(file);
    setUploadProgress(0);
  };

  const handleUploadSubmit = async () => {
    if (!selectedFile) return;

    setIsUploading(true);
    setUploadError(null);
    abortControllerRef.current = new AbortController();

    try {
      const job = await jobsApi.uploadJobFile(selectedFile, {
        priority: 0,
        video_language: videoLanguage,
        target_clip_count: targetClipCount,
        min_clip_duration: minDuration,
        max_clip_duration: maxDuration,
        copy_language: copyLanguage,
        signal: abortControllerRef.current.signal,
        onProgress: (pct) => setUploadProgress(pct),
      });

      toast.success("Upload complete!", `Dispatched job ${job.id}`);
      router.push(`/projects/${job.id}`);
    } catch (err: unknown) {
      const errObj = err as Error;
      if (errObj.name === "CanceledError" || errObj.message?.includes("canceled")) {
        toast.info("Upload cancelled", "File upload was stopped.");
      } else {
        setUploadError(errObj.message || "Upload failed. Please try again.");
      }
    } finally {
      setIsUploading(false);
    }
  };

  const handleCancelUpload = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setIsUploading(false);
    setUploadProgress(0);
  };

  const onUrlSubmit = async (values: UrlFormValues) => {
    try {
      const job = await jobsApi.submitJobUrl({
        source_url: values.source_url,
        priority: values.priority,
        video_language: videoLanguage,
        target_clip_count: targetClipCount,
        min_clip_duration: minDuration,
        max_clip_duration: maxDuration,
        copy_language: copyLanguage,
      });

      toast.success("Video enqueued!", `Tracking job ${job.id}`);
      router.push(`/projects/${job.id}`);
    } catch (err: unknown) {
      const errObj = err as Error;
      toast.error("Submission failed", errObj.message || "Failed to submit video URL.");
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-white">
          Ingest Video for Viral AI Processing
        </h2>
        <p className="text-xs text-[#94A3B8] mt-1">
          Upload a media file or provide a video link to transcribe, extract top viral hooks, and render 9:16 short clips.
        </p>
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full grid-cols-2">
          <TabsTrigger value="upload" className="gap-2">
            <UploadCloud className="h-4 w-4" />
            <span>Local Video Upload</span>
          </TabsTrigger>
          <TabsTrigger value="url" className="gap-2">
            <Globe className="h-4 w-4" />
            <span>YouTube / Remote URL</span>
          </TabsTrigger>
        </TabsList>

        {/* Tab 1: Local Upload */}
        <TabsContent value="upload">
          <Card className="bg-[#0F131D] border-[#1E2638]">
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Upload Video File</CardTitle>
              <CardDescription className="text-xs">
                Supports MP4, MOV, MKV, and WEBM up to 500MB with streaming upload.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {uploadError && (
                <div className="flex items-center gap-2 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-400">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{uploadError}</span>
                </div>
              )}

              {!selectedFile ? (
                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleFileDrop}
                  className={`relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 text-center transition-all ${
                    isDragging
                      ? "border-indigo-500 bg-indigo-500/10"
                      : "border-[#263147] bg-[#0A0D14]/60 hover:border-[#374563] hover:bg-[#0D121B]"
                  }`}
                >
                  <input
                    type="file"
                    accept="video/mp4,video/quicktime,video/x-matroska,video/webm"
                    onChange={handleFileInputChange}
                    className="absolute inset-0 opacity-0 cursor-pointer w-full h-full"
                  />
                  <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/10 text-indigo-400 mb-4 shadow-lg shadow-indigo-500/10">
                    <UploadCloud className="h-7 w-7" />
                  </div>
                  <h4 className="text-sm font-semibold text-white">
                    Drop your video here, or <span className="text-indigo-400">browse files</span>
                  </h4>
                  <p className="text-[11px] text-[#64748B] mt-1.5">
                    MP4, MOV, MKV or WEBM • Max 500MB
                  </p>
                </div>
              ) : (
                <div className="rounded-xl border border-[#263147] bg-[#141A28] p-4 space-y-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3 overflow-hidden">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600/20 text-indigo-400">
                        <FileVideo className="h-5 w-5" />
                      </div>
                      <div className="truncate">
                        <p className="text-xs font-semibold text-white truncate max-w-sm">
                          {selectedFile.name}
                        </p>
                        <p className="text-[11px] text-[#64748B]">
                          {formatBytes(selectedFile.size)}
                        </p>
                      </div>
                    </div>

                    {!isUploading && (
                      <button
                        onClick={() => setSelectedFile(null)}
                        className="rounded-lg p-1.5 text-[#64748B] hover:bg-[#1E2638] hover:text-white transition-colors"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    )}
                  </div>

                  {isUploading && (
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs font-medium text-[#94A3B8]">
                        <span>Uploading chunks to Julius storage...</span>
                        <span>{uploadProgress}%</span>
                      </div>
                      <Progress value={uploadProgress} />
                    </div>
                  )}

                  <div className="flex items-center gap-3 pt-2">
                    {!isUploading ? (
                      <Button onClick={handleUploadSubmit} className="w-full gap-2 font-semibold">
                        <Sparkles className="h-4 w-4" />
                        <span>Start Processing Video</span>
                      </Button>
                    ) : (
                      <Button
                        variant="secondary"
                        onClick={handleCancelUpload}
                        className="w-full text-red-400 hover:text-red-300"
                      >
                        Cancel Upload
                      </Button>
                    )}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Tab 2: Remote URL */}
        <TabsContent value="url">
          <Card className="bg-[#0F131D] border-[#1E2638]">
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Submit Video via URL</CardTitle>
              <CardDescription className="text-xs">
                Provide a YouTube, Vimeo, or direct public MP4 link for automated backend ingestion.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit(onUrlSubmit)} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
                    Video URL
                  </label>
                  <div className="relative">
                    <Globe className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                    <Input
                      placeholder="https://www.youtube.com/watch?v=..."
                      className="pl-9"
                      error={urlErrors.source_url?.message}
                      {...register("source_url")}
                    />
                  </div>
                  <p className="text-[11px] text-[#64748B] mt-1.5">
                    Full video will be streamed, normalized to EBU R128 (-16 LUFS), and transcribed.
                  </p>
                </div>

                <div>
                  <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
                    Processing Priority
                  </label>
                  <select
                    className="flex h-10 w-full rounded-lg border border-[#1E2638] bg-[#0F131D] px-3 py-2 text-xs text-[#F8FAFC] focus:border-indigo-500/60 focus:outline-none"
                    {...register("priority", { valueAsNumber: true })}
                  >
                    <option value="0">Normal Priority (0)</option>
                    <option value="5">High Priority (+5)</option>
                    <option value="10">Urgent Priority (+10)</option>
                  </select>
                </div>

                <Button
                  type="submit"
                  className="w-full gap-2 font-semibold"
                  isLoading={isSubmittingUrl}
                >
                  <Zap className="h-4 w-4" />
                  <span>Ingest & Generate Clips</span>
                </Button>
              </form>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* AI Extraction & Video Copy Options Card */}
      <Card className="bg-[#0F131D] border-[#1E2638]">
        <CardHeader className="pb-4 border-b border-[#1E2638]">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-400" />
            <CardTitle className="text-sm font-semibold">AI Extraction & Video Copy Options</CardTitle>
          </div>
          <CardDescription className="text-xs">
            Configure Faster-Whisper spoken language, clip target counts, duration boundaries, and overlay copy headlines.
          </CardDescription>
        </CardHeader>
        <CardContent className="pt-6 space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* 1. Video Language (Faster-Whisper) */}
            <div>
              <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
                Video Spoken Language (Faster-Whisper)
              </label>
              <select
                value={videoLanguage}
                onChange={(e) => setVideoLanguage(e.target.value)}
                className="flex h-10 w-full rounded-lg border border-[#1E2638] bg-[#141A28] px-3 py-2 text-xs text-[#F8FAFC] focus:border-indigo-500/60 focus:outline-none"
              >
                <option value="auto">Auto-Detect Language</option>
                <option value="en">English (en)</option>
                <option value="hi">Hindi (हिन्दी - hi)</option>
                <option value="es">Spanish (Español)</option>
                <option value="fr">French (Français)</option>
                <option value="de">German (Deutsch)</option>
                <option value="ja">Japanese (日本語)</option>
                <option value="zh">Chinese (中文)</option>
              </select>
              <p className="text-[11px] text-[#64748B] mt-1.5">
                Passed directly to Faster-Whisper so English is transcribed as English and Hindi in native Devanagari script.
              </p>
            </div>

            {/* 2. Number of Clips */}
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-medium text-[#94A3B8]">
                  Number of Clips Needed
                </label>
                <span className="text-xs font-bold font-mono text-indigo-400">
                  {targetClipCount} {targetClipCount === 1 ? "clip" : "clips"}
                </span>
              </div>
              <div className="grid grid-cols-5 gap-2">
                {[1, 3, 5, 8, 10].map((count) => (
                  <button
                    key={count}
                    type="button"
                    onClick={() => setTargetClipCount(count)}
                    className={`h-10 rounded-lg text-xs font-semibold border transition-all ${
                      targetClipCount === count
                        ? "border-indigo-500 bg-indigo-500/20 text-indigo-300"
                        : "border-[#1E2638] bg-[#141A28] text-slate-400 hover:text-white hover:border-[#2E3B55]"
                    }`}
                  >
                    {count} {count === 1 ? "Clip" : "Clips"}
                  </button>
                ))}
              </div>
              <p className="text-[11px] text-[#64748B] mt-1.5">
                Gemini will identify and rank the top {targetClipCount} viral segments.
              </p>
            </div>
          </div>

          {/* 3. Duration Sliders: 0 to 60 minutes */}
          <div className="rounded-xl border border-[#1E2638] bg-[#141A28]/60 p-4 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="text-xs font-semibold text-white">Clip Duration Range (0 - 60 Minutes)</h4>
                <p className="text-[11px] text-[#64748B] mt-0.5">
                  Set minimum and maximum duration constraints for extracted viral shorts (up to 60 minutes).
                </p>
              </div>
              <div className="rounded-full bg-indigo-500/10 border border-indigo-500/20 px-3 py-1 text-xs font-mono font-semibold text-indigo-400">
                {formatDurationLabel(minDuration)} — {formatDurationLabel(maxDuration)}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
              {/* Min Duration Slider */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#94A3B8]">Min Duration</span>
                  <span className="font-mono text-white font-medium">{formatDurationLabel(minDuration)}</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="3600"
                  step="15"
                  value={minDuration}
                  onChange={(e) => {
                    const val = Number(e.target.value);
                    setMinDuration(val);
                    if (val >= maxDuration) setMaxDuration(Math.min(3600, val + 15));
                  }}
                  className="w-full h-1.5 bg-[#1E2638] rounded-lg appearance-none cursor-pointer accent-indigo-500"
                />
                <div className="flex justify-between text-[10px] text-[#64748B]">
                  <span>0s</span>
                  <span>60m</span>
                </div>
              </div>

              {/* Max Duration Slider */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#94A3B8]">Max Duration</span>
                  <span className="font-mono text-white font-medium">{formatDurationLabel(maxDuration)}</span>
                </div>
                <input
                  type="range"
                  min="15"
                  max="3600"
                  step="15"
                  value={maxDuration}
                  onChange={(e) => {
                    const val = Number(e.target.value);
                    setMaxDuration(val);
                    if (val <= minDuration) setMinDuration(Math.max(0, val - 15));
                  }}
                  className="w-full h-1.5 bg-[#1E2638] rounded-lg appearance-none cursor-pointer accent-indigo-500"
                />
                <div className="flex justify-between text-[10px] text-[#64748B]">
                  <span>15s</span>
                  <span>60m</span>
                </div>
              </div>
            </div>
          </div>

          {/* 4. Copy Option & Language Selector */}
          <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <h4 className="text-xs font-semibold text-white flex items-center gap-2">
                  <span>Viral Copy Video Overlay</span>
                  <span className="text-[10px] bg-indigo-500/20 text-indigo-300 px-2 py-0.5 rounded-full font-mono">
                    POV Headline
                  </span>
                </h4>
                <p className="text-[11px] text-[#94A3B8] mt-1 leading-relaxed">
                  Choose whether to burn a viral POV headline on the video and select its language:
                </p>
              </div>

              {/* Copy Option Selection Pills */}
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => setCopyLanguage("none")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all ${
                    copyLanguage === "none"
                      ? "border-red-500/50 bg-red-500/20 text-red-300 shadow-md shadow-red-500/10"
                      : "border-[#1E2638] bg-[#141A28] text-slate-400 hover:text-white"
                  }`}
                >
                  No Copy (None)
                </button>
                <button
                  type="button"
                  onClick={() => setCopyLanguage("en")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all ${
                    copyLanguage === "en"
                      ? "border-indigo-500 bg-indigo-500 text-white shadow-md shadow-indigo-500/20"
                      : "border-[#1E2638] bg-[#141A28] text-slate-400 hover:text-white"
                  }`}
                >
                  English (pov_en)
                </button>
                <button
                  type="button"
                  onClick={() => setCopyLanguage("hi")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all ${
                    copyLanguage === "hi"
                      ? "border-indigo-500 bg-indigo-500 text-white shadow-md shadow-indigo-500/20"
                      : "border-[#1E2638] bg-[#141A28] text-slate-400 hover:text-white"
                  }`}
                >
                  Hindi (pov_hi)
                </button>
              </div>
            </div>

            {/* Explanation box */}
            <div className="pt-2 border-t border-indigo-500/10 text-[11px] text-slate-400 leading-relaxed">
              <span className="font-semibold text-indigo-300">How Copy Works: </span>
              Along with extracting each clip, Gemini crafts a punchy 5-6 word viral POV hook headline
              (e.g., &ldquo;When diplomacy fails this happens&rdquo; or &ldquo;जब कूटनीति विफल हो जाती है&rdquo;).
              If enabled (English or Hindi), this headline is permanently burned in a high-contrast banner at the top of the video to stop viewers from scrolling.
              If &ldquo;No Copy&rdquo; is selected, only the video and karaoke subtitles are rendered.
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
