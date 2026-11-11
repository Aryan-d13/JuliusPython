"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { jobsApi, ListJobsParams, SubmitJobUrlPayload } from "@/lib/api/jobs";
import { Job, JobListResponse, JobResultsResponse } from "@/lib/api/types";
import { toast } from "@/stores/use-toast";

export function useJobs(params?: ListJobsParams) {
  return useQuery<JobListResponse>({
    queryKey: ["jobs", params],
    queryFn: () => jobsApi.listJobs(params),
    refetchInterval: (query) => {
      // Auto-refresh every 8 seconds if there are active jobs in the list
      const hasActive = query.state.data?.items?.some(
        (j) => !["COMPLETED", "FAILED", "CANCELLED"].includes(j.status)
      );
      return hasActive ? 8000 : false;
    },
  });
}

export function useJob(jobId: string) {
  return useQuery<Job>({
    queryKey: ["job", jobId],
    queryFn: () => jobsApi.getJob(jobId),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      // Auto-poll every 2 seconds if job is in active execution state or not yet loaded
      if (!status) return 2000;
      return !["COMPLETED", "FAILED", "CANCELLED"].includes(status) ? 2000 : false;
    },
  });
}

export function useJobResults(jobId: string, enabled = true) {
  return useQuery<JobResultsResponse>({
    queryKey: ["job-results", jobId],
    queryFn: () => jobsApi.getJobResults(jobId),
    enabled: Boolean(jobId) && enabled,
    staleTime: 2 * 1000,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "RENDERING" ? 2500 : false;
    },
  });
}

export function useSubmitJobUrl() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: SubmitJobUrlPayload) => jobsApi.submitJobUrl(payload),
    onSuccess: (newJob) => {
      toast.success("Job submitted successfully!", `Tracking job ${newJob.id}`);
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err: Error) => {
      toast.error("Submission failed", err.message);
    },
  });
}

export function useCancelJob() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (jobId: string) => jobsApi.cancelJob(jobId),
    onSuccess: (updatedJob) => {
      toast.info("Job cancelled", `Job ${updatedJob.id} cancellation requested.`);
      queryClient.setQueryData(["job", updatedJob.id], updatedJob);
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err: Error) => {
      toast.error("Cancellation failed", err.message);
    },
  });
}

export function useRetryJob() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (jobId: string) => jobsApi.retryJob(jobId),
    onSuccess: (updatedJob) => {
      toast.success("Job requeued", `Job ${updatedJob.id} reset for retry.`);
      queryClient.setQueryData(["job", updatedJob.id], updatedJob);
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err: Error) => {
      toast.error("Retry failed", err.message);
    },
  });
}

