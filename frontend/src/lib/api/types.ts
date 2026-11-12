/**
 * TypeScript Data Transfer Objects matching FastAPI Pydantic Models.
 */

export type JobStatus =
  | "PENDING"
  | "QUEUED"
  | "DOWNLOADING"
  | "PREPARING_AUDIO"
  | "TRANSCRIBING"
  | "ANALYZING"
  | "RENDERING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url?: string | null;
  google_sub?: string | null;
  is_verified?: boolean;
  is_active?: boolean;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  token: string;
  token_type: string;
}

export interface Job {
  id: string;
  user_id?: string | null;
  custom_job_id?: string;
  status: JobStatus;
  current_stage: string | null;
  stage_progress: number;
  source_url: string | null;
  local_source_path: string | null;
  duration_seconds?: number;
  media_metadata?: {
    title?: string;
    duration?: number;
    thumbnail?: string;
    channel?: string;
    uploader?: string;
    [key: string]: unknown;
  };
  source_metadata?: {
    title?: string;
    duration?: number;
    thumbnail?: string;
    channel?: string;
    [key: string]: unknown;
  };
  video_language?: string;
  target_clip_count?: number;
  min_clip_duration?: number;
  max_clip_duration?: number;
  copy_language?: string;
  retry_count: number;
  max_retries: number;
  cancellation_requested: boolean;
  error_message: string | null;
  error_details?: Record<string, unknown> | null;
  clips_count: number;
  rendered_clips?: RenderedClip[];
  clips?: string[];
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface JobListResponse {
  items: Job[];
  jobs?: Job[];
  total: number;
  limit: number;
  offset: number;
}

export interface ClipCandidate {
  clip_id: string;
  start_time: number;
  end_time: number;
  duration: number;
  virality_score: number;
  hook: string;
  pov_en?: string;
  pov_hi?: string;
  summary: string;
  category: string;
  confidence_score: number;
  suggested_title?: string;
  key_moments?: string[];
}

export interface RenderedClip {
  clip_id: string;
  video_path: string;
  thumbnail_path?: string;
  duration: number;
  aspect_ratio: string;
  has_subtitles: boolean;
  virality_score?: number;
  hook?: string;
  pov_en?: string;
  pov_hi?: string;
  summary?: string;
}

export interface LibraryClip {
  clip_id: string;
  job_id: string;
  job_title: string;
  job_created_at: string;
  job_url?: string;
  video_language: string;
  copy_language: string;
  duration: number;
  aspect_ratio: string;
  thumbnail_url: string;
  video_url: string;
  hook?: string;
  pov_en?: string;
  pov_hi?: string;
  virality_score?: number;
  summary?: string;
}

export interface JobResultsResponse {
  job_id: string;
  status: JobStatus;
  candidates: ClipCandidate[];
  rendered_clips: RenderedClip[];
  clips: string[];
}

export interface JobDownloadProgress {
  stream_type?: string;
  stream_percent?: number;
  percent: number;
  downloaded_mb?: number;
  total_mb?: number;
  speed?: string;
  speed_str?: string;
  eta?: string;
  eta_str?: string;
}

export interface JobEventMessage {
  id?: number | string;
  event_id?: string;
  job_id: string;
  event_type: string;
  status: JobStatus;
  current_stage: string | null;
  stage_progress: number;
  timestamp: string;
  data?: {
    download?: JobDownloadProgress;
    error?: string;
    error_message?: string;
    clips_count?: number;
    [key: string]: unknown;
  };
  details?: Record<string, unknown>;
}

export interface ApiError {
  code: string;
  message: string;
  details?: unknown;
}

