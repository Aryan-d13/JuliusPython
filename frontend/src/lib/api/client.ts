import axios, { AxiosError } from "axios";

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    try {
      // 1. Check URL query param: ?api=https://...
      const urlParams = new URLSearchParams(window.location.search);
      const queryApi = urlParams.get("api");
      if (queryApi && queryApi.startsWith("http")) {
        const clean = queryApi.replace(/\/+$/, "");
        localStorage.setItem("julius_custom_api_url", clean);
        // Strip ?api= from browser address bar without reload
        urlParams.delete("api");
        const newSearch = urlParams.toString();
        const newUrl = window.location.pathname + (newSearch ? `?${newSearch}` : "");
        window.history.replaceState({}, document.title, newUrl);
        return clean;
      }
    } catch {
      // Ignore URL parsing errors
    }

    // 2. Check localStorage override
    try {
      const customApi = localStorage.getItem("julius_custom_api_url");
      if (customApi && customApi.startsWith("http")) {
        // If it was a stale ephemeral tunnel, discard it in favor of the permanent domain
        if (customApi.includes("trycloudflare.com")) {
          localStorage.removeItem("julius_custom_api_url");
        } else {
          return customApi.replace(/\/+$/, "");
        }
      }
    } catch {
      // Ignore localStorage errors
    }
  }

  return process.env.NEXT_PUBLIC_API_URL || "https://julius-api-s9a1.onrender.com";
}

export function setCustomApiUrl(url: string): void {
  if (typeof window !== "undefined") {
    const clean = url.trim().replace(/\/+$/, "");
    if (clean) {
      localStorage.setItem("julius_custom_api_url", clean);
    } else {
      localStorage.removeItem("julius_custom_api_url");
    }
  }
}

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: `${getApiBaseUrl()}/api/v1`,
  withCredentials: true, // Enables HttpOnly cookie forwarding
  headers: {
    "Content-Type": "application/json",
    "ngrok-skip-browser-warning": "true",
  },
});

// Dynamically attach current API base URL and bearer token if stored
apiClient.interceptors.request.use((config) => {
  const currentBase = getApiBaseUrl();
  config.baseURL = `${currentBase}/api/v1`;

  if (typeof window !== "undefined") {
    const token =
      sessionStorage.getItem("julius_token") ||
      localStorage.getItem("julius_token");
    if (token && !config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Centralized error normalization
apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ error?: { code?: string; message?: string; details?: unknown } }>) => {
    let message = "An unexpected error occurred. Please try again.";
    let code = "UNKNOWN_ERROR";

    if (error.response?.data?.error) {
      message = error.response.data.error.message || message;
      code = error.response.data.error.code || code;
    } else if (error.message) {
      message = error.message;
    }

    const enhancedError = new Error(message) as Error & {
      code: string;
      status?: number;
      details?: unknown;
    };
    enhancedError.code = code;
    enhancedError.status = error.response?.status;
    enhancedError.details = error.response?.data?.error?.details;

    return Promise.reject(enhancedError);
  }
);

