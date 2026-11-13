"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getApiBaseUrl } from "@/lib/api/client";
import { Job, JobEventMessage, JobStatus } from "@/lib/api/types";
import { jobsApi } from "@/lib/api/jobs";

export type SseConnectionStatus =
  | "connecting"
  | "connected"
  | "reconnecting"
  | "polling"
  | "closed";

interface UseJobEventsOptions {
  jobId: string;
  initialJob?: Job | null;
  enabled?: boolean;
}

export function useJobEvents({
  jobId,
  initialJob,
  enabled = true,
}: UseJobEventsOptions) {
  const queryClient = useQueryClient();
  const [connectionStatus, setConnectionStatus] =
    useState<SseConnectionStatus>("connecting");
  const [lastEvent, setLastEvent] = useState<JobEventMessage | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const pollingIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectAttemptsRef = useRef<number>(0);
  const lastEventIdRef = useRef<string | null>(null);
  const initialJobRef = useRef<Job | null | undefined>(initialJob);
  initialJobRef.current = initialJob;

  const STATUS_ORDER: Record<string, number> = {
    PENDING: 0,
    QUEUED: 0,
    DOWNLOADING: 1,
    PREPARING_AUDIO: 1,
    TRANSCRIBING: 2,
    ANALYZING: 3,
    RENDERING: 4,
    COMPLETED: 5,
    FAILED: 6,
    CANCELLED: 6,
  };

  const highestRankRef = useRef<number>(
    initialJob?.status ? (STATUS_ORDER[initialJob.status] ?? 0) : 0
  );

  const isTerminal = (status?: JobStatus): boolean => {
    return status === "COMPLETED" || status === "FAILED" || status === "CANCELLED";
  };

  // Helper to update TanStack Query cache
  const updateJobCache = useCallback(
    (updater: (prev: Job) => Job) => {
      queryClient.setQueryData<Job>(["job", jobId], (old) => {
        if (!old) return old;
        return updater(old);
      });
    },
    [queryClient, jobId]
  );

  // Fallback Polling Function
  const startPollingFallback = useCallback(() => {
    if (pollingIntervalRef.current) return;
    setConnectionStatus("polling");

    pollingIntervalRef.current = setInterval(async () => {
      try {
        const freshJob = await jobsApi.getJob(jobId);
        queryClient.setQueryData<Job>(["job", jobId], freshJob);
        if (freshJob.status === "RENDERING") {
          queryClient.invalidateQueries({ queryKey: ["job-results", jobId] });
        }
        if (isTerminal(freshJob.status)) {
          if (pollingIntervalRef.current) {
            clearInterval(pollingIntervalRef.current);
            pollingIntervalRef.current = null;
          }
          setConnectionStatus("closed");
          queryClient.invalidateQueries({ queryKey: ["job-results", jobId] });
          queryClient.invalidateQueries({ queryKey: ["jobs"] });
        }
      } catch (err) {
        console.error("Status polling failed:", err);
      }
    }, 2500);
  }, [jobId, queryClient]);

  // Connect to SSE stream
  const connectSSE = useCallback(() => {
    if (!jobId || !enabled) return;

    // Do not connect if already in terminal state
    const currentJob = queryClient.getQueryData<Job>(["job", jobId]) || initialJobRef.current;
    if (currentJob && isTerminal(currentJob.status)) {
      setConnectionStatus("closed");
      return;
    }

    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }

    const token =
      typeof window !== "undefined"
        ? sessionStorage.getItem("julius_token") || localStorage.getItem("julius_token")
        : null;
    let streamUrl = `${getApiBaseUrl()}/api/v1/jobs/${jobId}/events`;
    const params = new URLSearchParams();
    if (lastEventIdRef.current) {
      params.set("last_event_id", lastEventIdRef.current);
    }
    if (token) {
      params.set("token", token);
    }
    const queryString = params.toString();
    if (queryString) {
      streamUrl += `?${queryString}`;
    }

    try {
      const es = new EventSource(streamUrl, { withCredentials: true });
      eventSourceRef.current = es;

      es.onopen = () => {
        setConnectionStatus("connected");
        reconnectAttemptsRef.current = 0;
      };

      const handleEventMessage = (event: MessageEvent) => {
        try {
          if (event.lastEventId) {
            lastEventIdRef.current = event.lastEventId;
          }

          const parsed: JobEventMessage = JSON.parse(event.data);
          const newStatus = parsed.status;
          const newRank = newStatus ? (STATUS_ORDER[newStatus] ?? -1) : -1;

          // Only update lastEvent if it doesn't regress behind our highest seen rank
          if (newRank >= highestRankRef.current) {
            highestRankRef.current = newRank;
            setLastEvent(parsed);
          }

          // Reactively sync Job in React Query cache with monotonic protection
          updateJobCache((prev) => {
            const prevRank = STATUS_ORDER[prev.status] ?? 0;
            // Reject backwards state transitions (e.g. late DOWNLOADING event arriving after TRANSCRIBING)
            if (newRank >= 0 && newRank < prevRank) {
              return prev;
            }

            return {
              ...prev,
              status: parsed.status || prev.status,
              current_stage: parsed.current_stage || prev.current_stage,
              stage_progress:
                typeof parsed.stage_progress === "number"
                  ? Math.max(parsed.stage_progress, newRank > prevRank ? parsed.stage_progress : prev.stage_progress)
                  : prev.stage_progress,
              error_message:
                parsed.status === "FAILED"
                  ? String(
                      parsed.data?.error ||
                      parsed.data?.error_message ||
                      parsed.details?.error ||
                      prev.error_message ||
                      "Processing failed"
                    )
                  : prev.error_message,
            };
          });

          // If job reached terminal state or stream ended, close stream cleanly
          if (isTerminal(parsed.status) || parsed.event_type === "END") {
            es.close();
            eventSourceRef.current = null;
            setConnectionStatus("closed");
            // Invalidate queries so clip results load immediately
            queryClient.invalidateQueries({ queryKey: ["job", jobId] });
            queryClient.invalidateQueries({ queryKey: ["job-results", jobId] });
            queryClient.invalidateQueries({ queryKey: ["jobs"] });
          } else if (parsed.event_type === "CLIP_RENDERED") {
            // Real-time progressive delivery: immediately sync newly rendered clip
            queryClient.invalidateQueries({ queryKey: ["job-results", jobId] });
            queryClient.invalidateQueries({ queryKey: ["job", jobId] });
          }
        } catch (e) {
          console.error("Failed to parse SSE event message:", e);
        }
      };

      es.onmessage = handleEventMessage;
      const EVENT_TYPES = [
        "SNAPSHOT",
        "STAGE_PROGRESS",
        "STAGE_COMPLETED",
        "STATUS_CHANGE",
        "CLIP_RENDERED",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "ENQUEUED",
        "REQUEUED",
        "ERROR",
        "END",
      ];
      EVENT_TYPES.forEach((type) => {
        es.addEventListener(type, handleEventMessage as EventListener);
      });

      es.onerror = async () => {
        es.close();
        eventSourceRef.current = null;

        // Verify with REST API whether job has reached a terminal state
        try {
          const freshJob = await jobsApi.getJob(jobId);
          queryClient.setQueryData<Job>(["job", jobId], freshJob);
          if (isTerminal(freshJob.status)) {
            setConnectionStatus("closed");
            queryClient.invalidateQueries({ queryKey: ["job-results", jobId] });
            queryClient.invalidateQueries({ queryKey: ["jobs"] });
            return;
          }
        } catch {
          // ignore error and proceed to reconnect or polling
        }

        reconnectAttemptsRef.current += 1;
        if (reconnectAttemptsRef.current > 3) {
          // Fallback to active polling after 3 failed attempts
          startPollingFallback();
        } else {
          setConnectionStatus("reconnecting");
          const delay = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 5000);
          reconnectTimeoutRef.current = setTimeout(connectSSE, delay);
        }
      };
    } catch {
      startPollingFallback();
    }
  }, [jobId, enabled, queryClient, updateJobCache, startPollingFallback]);

  useEffect(() => {
    connectSSE();

    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
      }
    };
  }, [connectSSE]);

  return {
    connectionStatus,
    lastEvent,
    reconnect: connectSSE,
  };
}

