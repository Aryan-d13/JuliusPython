import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDuration(seconds?: number | null): string {
  if (typeof seconds !== "number" || isNaN(seconds) || seconds < 0) return "0:00";
  const hours = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  if (hours > 0) {
    return `${hours}:${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  }
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function extractYouTubeId(url?: string | null): string | null {
  if (!url) return null;
  const match = url.match(
    /(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:.*&)?v=|v\/|embed\/|shorts\/))([a-zA-Z0-9_-]+)/
  );
  return match ? match[1] : null;
}

export function getJobDisplayTitle(job: {
  id: string;
  custom_job_id?: string;
  source_url?: string | null;
  local_source_path?: string | null;
  media_metadata?: { title?: string; [key: string]: unknown };
  source_metadata?: { title?: string; [key: string]: unknown };
}): string {
  if (job.media_metadata?.title && typeof job.media_metadata.title === "string") {
    return job.media_metadata.title;
  }
  if (job.source_metadata?.title && typeof job.source_metadata.title === "string") {
    return job.source_metadata.title;
  }
  if (job.custom_job_id && job.custom_job_id.trim()) {
    return job.custom_job_id;
  }
  if (job.source_url) {
    const ytId = extractYouTubeId(job.source_url);
    if (ytId) {
      return `YouTube Video (${ytId})`;
    }
    return job.source_url.replace(/^https?:\/\/(www\.)?/, "");
  }
  if (job.local_source_path) {
    const filename = job.local_source_path.split(/[\\/]/).pop();
    if (filename) return filename;
  }
  return `Job ${job.id.substring(0, 12)}`;
}

export function getJobThumbnail(job: {
  source_url?: string | null;
  media_metadata?: { thumbnail?: string; [key: string]: unknown };
  source_metadata?: { thumbnail?: string; [key: string]: unknown };
}): string | null {
  if (job.media_metadata?.thumbnail && typeof job.media_metadata.thumbnail === "string") {
    return job.media_metadata.thumbnail;
  }
  if (job.source_metadata?.thumbnail && typeof job.source_metadata.thumbnail === "string") {
    return job.source_metadata.thumbnail;
  }
  const ytId = extractYouTubeId(job.source_url);
  if (ytId) {
    return `https://img.youtube.com/vi/${ytId}/hqdefault.jpg`;
  }
  return null;
}

export function formatBytes(bytes: number, decimals = 1): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
}

export function formatRelativeTime(dateInput: string | Date | null | undefined): string {
  if (!dateInput) return "Just now";
  const date = new Date(dateInput);
  if (isNaN(date.getTime())) return "Just now";

  const now = new Date();
  const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000);

  if (diffSec < 10) return "Just now";
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}


export async function downloadClipFile(urlOrBlob: string, filename: string): Promise<void> {
  if (urlOrBlob.startsWith("blob:") || urlOrBlob.startsWith("data:")) {
    const link = document.createElement("a");
    link.href = urlOrBlob;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    return;
  }

  try {
    const headers: HeadersInit = {
      "ngrok-skip-browser-warning": "true",
    };
    try {
      const token =
        typeof window !== "undefined"
          ? sessionStorage.getItem("julius_token") || localStorage.getItem("julius_token")
          : null;
      if (token) headers["Authorization"] = `Bearer ${token}`;
    } catch {}

    const res = await fetch(urlOrBlob, { method: "GET", headers });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const blob = await res.blob();
    const blobUrl = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(blobUrl), 15000);
  } catch {
    const downloadUrl = urlOrBlob.includes("?")
      ? `${urlOrBlob}&download=true`
      : `${urlOrBlob}?download=true`;
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }
}
