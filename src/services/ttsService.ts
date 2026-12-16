import type { TtsJob, TtsJobRequest } from "@/types/api";

import { ApiError, apiBlob, apiRequest } from "./api";

/** POST /tts/jobs — queues speech generation for the text. */
export function createTtsJob(request: TtsJobRequest, signal?: AbortSignal): Promise<TtsJob> {
  return apiRequest<TtsJob>("/tts/jobs", { method: "POST", body: request, signal });
}

/** GET /tts/jobs/{job_id} — status and progress, plus the audio reference once completed. */
export function getTtsJob(jobId: string, signal?: AbortSignal): Promise<TtsJob> {
  return apiRequest<TtsJob>(`/tts/jobs/${encodeURIComponent(jobId)}`, { signal });
}

/** Downloads the audio a completed job produced (GET /files/{id}/download). */
export function fetchTtsAudio(job: TtsJob, signal?: AbortSignal): Promise<Blob> {
  if (job.download_url) return apiBlob(job.download_url, signal);
  if (job.audio_file_id) {
    return apiBlob(`/files/${encodeURIComponent(job.audio_file_id)}/download`, signal);
  }
  return Promise.reject(
    new ApiError("The server finished the job but returned no audio file.", {
      code: "MISSING_AUDIO",
      status: 200,
    }),
  );
}
