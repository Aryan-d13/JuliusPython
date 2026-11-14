"use client";

import React, { useEffect, useState, useRef } from "react";
import { Loader2, AlertCircle, RefreshCw } from "lucide-react";

export interface SafeVideoPlayerProps
  extends React.VideoHTMLAttributes<HTMLVideoElement> {
  src: string;
  fallbackErrorMessage?: string;
  onBlobReady?: (blobUrl: string) => void;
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
  ...rest
}: SafeVideoPlayerProps) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const activeBlobRef = useRef<string | null>(null);

  useEffect(() => {
    // If no src, reset state
    if (!src) {
      if (activeBlobRef.current) {
        URL.revokeObjectURL(activeBlobRef.current);
        activeBlobRef.current = null;
      }
      setBlobUrl(null);
      setLoading(false);
      setError(null);
      return;
    }

    // If src is already a blob or data URL, pass straight through
    if (src.startsWith("blob:") || src.startsWith("data:")) {
      setBlobUrl(src);
      setLoading(false);
      setError(null);
      onBlobReady?.(src);
      return;
    }

    let isCancelled = false;
    const controller = new AbortController();

    setLoading(true);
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
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status} (${response.statusText || "Error"})`);
        }
        return response.blob();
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
        onBlobReady?.(url);
      })
      .catch((err) => {
        if (isCancelled || err.name === "AbortError") return;
        console.warn("SafeVideoPlayer: blob fetch failed, falling back to direct stream:", err);
        setError(err.message || "Failed to load video");
        setLoading(false);
      });

    return () => {
      isCancelled = true;
      controller.abort();
    };
  }, [src, retryKey, onBlobReady]);

  // Clean up object URL when component unmounts
  useEffect(() => {
    return () => {
      if (activeBlobRef.current) {
        URL.revokeObjectURL(activeBlobRef.current);
        activeBlobRef.current = null;
      }
    };
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-full w-full min-h-[260px] bg-black/70 text-slate-300 gap-3 p-4">
        <Loader2 className="h-8 w-8 animate-spin text-red-500" />
        <span className="text-xs text-slate-300 font-medium tracking-wide">
          Buffering clip preview...
        </span>
      </div>
    );
  }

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
    <video
      src={blobUrl || src}
      className={className}
      autoPlay={autoPlay}
      controls={controls}
      playsInline={playsInline}
      preload={preload}
      {...rest}
    />
  );
}

