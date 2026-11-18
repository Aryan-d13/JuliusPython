import { apiClient, getApiBaseUrl } from "./client";
import { Job, JobListResponse, JobResultsResponse, LibraryClip } from "./types";

export interface SubmitJobUrlPayload {
  source_url: string;
  priority?: number;
  custom_job_id?: string;
  video_language?: string;
  target_clip_count?: number;
  min_clip_duration?: number;
  max_clip_duration?: number;
  copy_language?: string;
}

export interface ListJobsParams {
  status?: string;
  limit?: number;
  offset?: number;
}

export const jobsApi = {
  async submitJobUrl(payload: SubmitJobUrlPayload): Promise<Job> {
    const res = await apiClient.post<Job>("/jobs", payload);
    return res.data;
  },

  async uploadJobFile(
    file: File,
    options?: {
      priority?: number;
      custom_job_id?: string;
      video_language?: string;
      target_clip_count?: number;
      min_clip_duration?: number;
      max_clip_duration?: number;
      copy_language?: string;
      onProgress?: (percent: number) => void;
      signal?: AbortSignal;
    }
  ): Promise<Job> {
    const formData = new FormData();
    formData.append("file", file);
    if (options?.priority !== undefined) {
      formData.append("priority", options.priority.toString());
    }
    if (options?.custom_job_id) {
      formData.append("custom_job_id", options.custom_job_id);
    }
    if (options?.video_language) {
      formData.append("video_language", options.video_language);
    }
    if (options?.target_clip_count !== undefined) {
      formData.append("target_clip_count", options.target_clip_count.toString());
    }
    if (options?.min_clip_duration !== undefined) {
      formData.append("min_clip_duration", options.min_clip_duration.toString());
    }
    if (options?.max_clip_duration !== undefined) {
      formData.append("max_clip_duration", options.max_clip_duration.toString());
    }
    if (options?.copy_language) {
      formData.append("copy_language", options.copy_language);
    }

    const res = await apiClient.post<Job>("/jobs/upload", formData, {
      headers: {
        "Content-Type": "multipart/form-data",
      },
      signal: options?.signal,
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total && options?.onProgress) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          options.onProgress(percent);
        }
      },
    });
    return res.data;
  },

  async listJobs(params?: ListJobsParams): Promise<JobListResponse> {
    const res = await apiClient.get<JobListResponse>("/jobs", { params });
    return res.data;
  },

  async getJob(jobId: string): Promise<Job> {
    const res = await apiClient.get<Job>(`/jobs/${jobId}`);
    return res.data;
  },

  async cancelJob(jobId: string): Promise<Job> {
    const res = await apiClient.post<Job>(`/jobs/${jobId}/cancel`);
    return res.data;
  },

  async retryJob(jobId: string): Promise<Job> {
    const res = await apiClient.post<Job>(`/jobs/${jobId}/retry`);
    return res.data;
  },

  async getJobResults(jobId: string): Promise<JobResultsResponse> {
    const res = await apiClient.get<JobResultsResponse>(`/jobs/${jobId}/results`);
    return res.data;
  },

  async getLibraryClips(): Promise<LibraryClip[]> {
    const res = await apiClient.get<LibraryClip[]>("/jobs/clips");
    return res.data;
  },

  getClipVideoUrl(jobId: string, clipId: string, download: boolean = false): string {
    const token =
      typeof window !== "undefined"
        ? sessionStorage.getItem("julius_token") || localStorage.getItem("julius_token")
        : null;
    const base = `${getApiBaseUrl()}/api/v1/jobs/${jobId}/clips/${clipId}/video`;
    const params = new URLSearchParams();
    if (token) params.set("token", token);
    if (download) params.set("download", "true");
    params.set("ngrok-skip-browser-warning", "true");
    return `${base}?${params.toString()}`;
  },

  getClipThumbnailUrl(jobId: string, clipId: string): string {
    const token =
      typeof window !== "undefined"
        ? sessionStorage.getItem("julius_token") || localStorage.getItem("julius_token")
        : null;
    const base = `${getApiBaseUrl()}/api/v1/jobs/${jobId}/clips/${clipId}/thumbnail`;
    const params = new URLSearchParams();
    if (token) params.set("token", token);
    params.set("ngrok-skip-browser-warning", "true");
    return `${base}?${params.toString()}`;
  },
};

