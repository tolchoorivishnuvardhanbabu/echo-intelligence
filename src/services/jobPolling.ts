import type { JobBase } from "@/types/api";

import { ApiError, messageForCode } from "./api";

const TERMINAL = new Set(["completed", "failed", "cancelled"]);

function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("Polling was cancelled.", "AbortError"));
    };
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

/**
 * Asks the server for a job's status until it finishes (the baseline progress mechanism,
 * GET /{stt|tts}/jobs/{id}). Resolves with the completed job; rejects when the job failed
 * or was cancelled, and tolerates a couple of dropped requests in a row.
 */
export async function pollJob<T extends JobBase>(
  fetchJob: (signal: AbortSignal) => Promise<T>,
  options: { signal: AbortSignal; onUpdate?: (job: T) => void; intervalMs?: number },
): Promise<T> {
  const { signal, onUpdate, intervalMs = 1200 } = options;
  let networkFailures = 0;
  for (;;) {
    let job: T | null = null;
    try {
      job = await fetchJob(signal);
      networkFailures = 0;
    } catch (error) {
      const dropped = error instanceof ApiError && error.code === "NETWORK_ERROR";
      if (!dropped || ++networkFailures > 3) throw error;
    }
    if (job) {
      onUpdate?.(job);
      if (job.status === "completed") return job;
      if (TERMINAL.has(job.status)) {
        const code = job.error?.code ?? job.error_code ?? job.status.toUpperCase();
        const fallback =
          job.status === "cancelled" ? "This job was cancelled." : "The server could not finish this job.";
        const message = job.error?.message ?? job.error_message;
        throw new ApiError(message || messageForCode(code, null).replace("Something went wrong.", fallback), {
          code,
          status: 200,
        });
      }
    }
    await wait(intervalMs, signal);
  }
}
