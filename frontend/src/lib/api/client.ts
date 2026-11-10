import axios, { AxiosError } from "axios";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  withCredentials: true, // Enables HttpOnly cookie forwarding
  headers: {
    "Content-Type": "application/json",
  },
});

// Attach bearer token if stored in memory/sessionStorage (optional fallback)
apiClient.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = sessionStorage.getItem("julius_token");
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

