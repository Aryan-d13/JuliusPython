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

export default function NewProjectPage() {
  const router = useRouter();

  // Tab State
  const [activeTab, setActiveTab] = React.useState("upload");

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
    </div>
  );
}
