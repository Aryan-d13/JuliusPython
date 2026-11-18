"use client";

import React, { useEffect, useState, useRef } from "react";
import { Loader2, AlertCircle, RefreshCw } from "lucide-react";

export interface SafeVideoPlayerProps
  extends Omit<React.VideoHTMLAttributes<HTMLVideoElement>, "onProgress"> {
  src: string;
  fallbackErrorMessage?: string;
  onBlobReady?: (blobUrl: string) => void;
  onLoadingChange?: (loading: boolean) => void;
  onProgress?: (percent: number, loadedBytes: number, totalBytes: number) => void;
}

export function SafeVideoPlayer({
  src,
  className = "h-full w-full object-contain",
  autoPlay = true,
  controls = true,
  playsInline = true,
  preload = "metadata",
  fallbackErrorMessage = "Unable to preview video stream.",
  onBlobReady,
  onLoadingChange,
  onProgress,
  ...rest
}: SafeVideoPlayerProps) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [loadedBytes, setLoadedBytes] = useState(0);
  const [totalBytes, setTotalBytes] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const activeBlobRef = useRef<string | null>(null);

  // Keep latest callbacks in refs so changing their function references NEVER cancels or restarts the fetch stream
  const onBlobReadyRef = useRef(onBlobReady);
  onBlobReadyRef.current = onBlobReady;

  const onLoadingChangeRef = useRef(onLoadingChange);
  onLoadingChangeRef.current = onLoadingChange;

  const onProgressRef = useRef(onProgress);
  onProgressRef.current = onProgress;

  useEffect(() => {
    // If no src, reset state
    if (!src) {
      if (activeBlobRef.current) {
        URL.revokeObjectURL(activeBlobRef.current);
        activeBlobRef.current = null;
      }
      setBlobUrl(null);
      setLoading(false);
      setProgress(0);
      setLoadedBytes(0);
      setTotalBytes(0);
      onLoadingChangeRef.current?.(false);
      setError(null);
      return;
    }

    // If src is already a blob or data URL, pass straight through
    if (src.startsWith("blob:") || src.startsWith("data:")) {
      setBlobUrl(src);
      setLoading(false);
      setProgress(100);
      onLoadingChangeRef.current?.(false);
      onProgressRef.current?.(100, 0, 0);
      setError(null);
      onBlobReadyRef.current?.(src);
      return;
    }

    let isCancelled = false;
    const controller = new AbortController();

    setLoading(true);
    setProgress(0);
    setLoadedBytes(0);
    setTotalBytes(0);
    onLoadingChangeRef.current?.(true);
    onProgressRef.current?.(0, 0, 0);
    setError(null);

    const headers: HeadersInit = {
      "ngrok-skip-browser-warning": "true",
    };

    try {
      const token =
        typeof window !== "undefined"
          ? sessionStorage.getItem("julius_token") ||
            localStorage.getItem("julius_token")
          : null;
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }
    } catch {
      // Ignore storage access restrictions
    }

    fetch(src, {
      method: "GET",
      headers,
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status} (${response.statusText || "Error"})`);
        }

        const contentLengthHeader = response.headers.get("content-length");
        const total = contentLengthHeader ? parseInt(contentLengthHeader, 10) : 0;
        if (!isCancelled) {
          setTotalBytes(total);
        }

        // Fallback if ReadableStream is not supported
        if (!response.body) {
          return response.blob();
        }

        const reader = response.body.getReader();
        const chunks: Uint8Array[] = [];
        let received = 0;
        let lastReportTime = 0;
        let lastReportedPct = -1;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (value) {
            chunks.push(value);
            received += value.length;

            const now = Date.now();
            const pct = total > 0 ? Math.min(100, Math.round((received / total) * 100)) : 0;

            // Throttle state updates to keep UI fluid without flooding React render cycles
            if (now - lastReportTime > 80 || pct !== lastReportedPct) {
              lastReportTime = now;
              lastReportedPct = pct;

              if (!isCancelled) {
                setLoadedBytes(received);
                if (total > 0) {
                  setProgress(pct);
                  onProgressRef.current?.(pct, received, total);
                } else {
                  onProgressRef.current?.(0, received, 0);
                }
              }
            }
          }
        }

        if (!isCancelled) {
          setLoadedBytes(received);
          setProgress(100);
          onProgressRef.current?.(100, received, total > 0 ? total : received);
        }

        return new Blob(chunks as BlobPart[], { type: "video/mp4" });
      })
      .then((blob) => {
        if (isCancelled) return;

        // Revoke any previous blob URL to prevent memory leaks
        if (activeBlobRef.current) {
          URL.revokeObjectURL(activeBlobRef.current);
          activeBlobRef.current = null;
        }

        const url = URL.createObjectURL(blob);
        activeBlobRef.current = url;
        setBlobUrl(url);
        setLoading(false);
        setProgress(100);
        onLoadingChangeRef.current?.(false);
        onProgressRef.current?.(100, blob.size, blob.size);
        onBlobReadyRef.current?.(url);
      })
      .catch((err) => {
        if (isCancelled || err.name === "AbortError") return;
        console.warn("SafeVideoPlayer: blob fetch failed, falling back to direct stream:", err);
        // Gracefully fall back to direct stream in the native <video> tag
        setBlobUrl(src);
        setError(null);
        setLoading(false);
        onLoadingChangeRef.current?.(false);
        onBlobReadyRef.current?.(src);
      });

    return () => {
      isCancelled = true;
      controller.abort();
    };
  }, [src, retryKey]);

  // Clean up object URL when component unmounts
  useEffect(() => {
    return () => {
      if (activeBlobRef.current) {
        URL.revokeObjectURL(activeBlobRef.current);
        activeBlobRef.current = null;
      }
    };
  }, []);

  if (error && !blobUrl) {
    return (
      <div className="flex flex-col items-center justify-center h-full w-full min-h-[260px] bg-black/85 text-center p-6 gap-3">
        <AlertCircle className="h-8 w-8 text-amber-400" />
        <div className="space-y-1">
          <p className="text-xs text-amber-300 font-semibold">{fallbackErrorMessage}</p>
          <p className="text-[11px] text-slate-400 max-w-xs leading-relaxed">
            Direct video stream was interrupted. You can retry or download the file directly.
          </p>
        </div>
        <button
          onClick={() => setRetryKey((k) => k + 1)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/15 text-xs text-white transition-colors"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Retry Loading</span>
        </button>
      </div>
    );
  }

  return (
    <div className="relative w-full h-full flex items-center justify-center bg-black overflow-hidden">
      <video
        src={blobUrl || src}
        className={className}
        autoPlay={autoPlay}
        controls={controls}
        playsInline={playsInline}
        preload={preload}
        onError={(e) => {
          console.warn("Direct video stream playback error:", e);
          setError("Direct video stream was interrupted. You can retry or download the file directly.");
        }}
        {...rest}
      />
      {loading && !blobUrl && (
        <div className="absolute top-2.5 right-2.5 z-20 flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-black/80 backdrop-blur-md border border-[#232B3E] text-[11px] text-slate-200 pointer-events-none shadow-lg animate-in fade-in duration-150">
          <Loader2 className="h-3 w-3 animate-spin text-red-500 shrink-0" />
          <span className="font-medium tracking-tight">
            {progress > 0
              ? `Buffering ${progress}%`
              : loadedBytes > 0
              ? `Buffering ${(loadedBytes / (1024 * 1024)).toFixed(1)} MB`
              : "Buffering clip..."}
          </span>
        </div>
      )}
    </div>
  );
}
