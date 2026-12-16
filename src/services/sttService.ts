import type { SttJob, SttJobOptions } from "@/types/api";

import { apiRequest, apiUpload } from "./api";

/** POST /stt/jobs — uploads the audio and queues transcription (and translation, if asked). */
export function createSttJob(
  file: File,
  options: SttJobOptions,
  transport: { onUploadProgress?: (fraction: number) => void; signal?: AbortSignal } = {},
): Promise<SttJob> {
  const form = new FormData();
  form.append("file", file, file.name);
  if (options.targetLanguage) form.append("target_language", options.targetLanguage);
  return apiUpload<SttJob>("/stt/jobs", form, {
    ...(transport.onUploadProgress ? { onProgress: transport.onUploadProgress } : {}),
    signal: transport.signal,
  });
}

/** GET /stt/jobs/{job_id} — status and progress, plus the result once completed. */
export function getSttJob(jobId: string, signal?: AbortSignal): Promise<SttJob> {
  return apiRequest<SttJob>(`/stt/jobs/${encodeURIComponent(jobId)}`, { signal });
}
