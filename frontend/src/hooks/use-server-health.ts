"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { getApiBaseUrl } from "@/lib/api/client";

export type ServerHealthState = "online" | "offline" | "checking";

interface UseServerHealthReturn {
  isOnline: boolean;
  status: ServerHealthState;
  lastChecked: Date | null;
  checkHealth: () => Promise<boolean>;
}

export function useServerHealth(pollIntervalMs = 15000): UseServerHealthReturn {
  const [status, setStatus] = useState<ServerHealthState>("checking");
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const isMountedRef = useRef(true);

  const checkHealth = useCallback(async (): Promise<boolean> => {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 8000);
      const baseUrl = getApiBaseUrl();

      const res = await fetch(`${baseUrl}/api/v1/health`, {
        method: "GET",
        signal: controller.signal,
        cache: "no-store",
        headers: {
          Accept: "application/json",
          "ngrok-skip-browser-warning": "true",
        },
      });

      clearTimeout(timeoutId);

      if (res.ok) {
        const data = await res.json().catch(() => ({}));
        const healthy = data.status === "ok" || data.status === "degraded";
        if (isMountedRef.current) {
          setStatus(healthy ? "online" : "offline");
          setLastChecked(new Date());
        }
        return healthy;
      } else {
        if (isMountedRef.current) {
          setStatus("offline");
          setLastChecked(new Date());
        }
        return false;
      }
    } catch {
      if (isMountedRef.current) {
        setStatus("offline");
        setLastChecked(new Date());
      }
      return false;
    }
  }, []);

  useEffect(() => {
    isMountedRef.current = true;
    let timerId: ReturnType<typeof setTimeout>;

    const poll = async () => {
      const ok = await checkHealth();
      if (isMountedRef.current) {
        // Fast 3.5s retry while starting/offline; standard interval once online
        const delay = ok ? pollIntervalMs : 3500;
        timerId = setTimeout(poll, delay);
      }
    };

    poll();

    const handleFocus = () => {
      checkHealth();
    };

    window.addEventListener("focus", handleFocus);
    window.addEventListener("online", handleFocus);

    return () => {
      isMountedRef.current = false;
      clearTimeout(timerId);
      window.removeEventListener("focus", handleFocus);
      window.removeEventListener("online", handleFocus);
    };
  }, [checkHealth, pollIntervalMs]);

  return {
    isOnline: status === "online",
    status,
    lastChecked,
    checkHealth,
  };
}

