import type { JobListPage, JobStatus, JobSummary, JobType } from "@/types/api";

import { apiRequest } from "./api";

const STATUSES: readonly JobStatus[] = ["queued", "processing", "completed", "failed", "cancelled"];

function text(value: unknown): string | null {
  return typeof value === "string" && value !== "" ? value : null;
}

function toSummary(raw: unknown): JobSummary | null {
  if (typeof raw !== "object" || raw === null) return null;
  const row = raw as Record<string, unknown>;
  const id = text(row["id"]) ?? text(row["job_id"]);
  const type = row["type"];
  const status = row["status"];
  if (!id || (type !== "stt" && type !== "tts")) return null;
  if (typeof status !== "string" || !(STATUSES as readonly string[]).includes(status)) return null;
  const params = row["params"];
  return {
    id,
    type,
    status: status as JobStatus,
    stage: text(row["stage"]),
    progress: typeof row["progress"] === "number" ? row["progress"] : null,
    params:
      typeof params === "object" && params !== null ? (params as Record<string, unknown>) : {},
    errorMessage: text(row["error_message"]),
    createdAt: text(row["created_at"]),
    completedAt: text(row["completed_at"]),
  };
}

/** GET /jobs — one page of past jobs, newest first. */
export async function listJobs(
  query: { type?: JobType; limit?: number; cursor?: string | null } = {},
  signal?: AbortSignal,
): Promise<JobListPage> {
  const body = await apiRequest<unknown>("/jobs", {
    query: { type: query.type, limit: query.limit ?? 20, cursor: query.cursor },
    signal,
  });
  const envelope = typeof body === "object" && body !== null ? (body as Record<string, unknown>) : {};
  const rows = Array.isArray(body) ? body : (envelope["items"] ?? envelope["jobs"]);
  const items = (Array.isArray(rows) ? rows : [])
    .map(toSummary)
    .filter((job): job is JobSummary => job !== null);
  return { items, nextCursor: text(envelope["next_cursor"]) };
}

/** DELETE /jobs/{job_id} — cancels a queued job, or deletes a finished job and its files. */
export async function deleteJob(jobId: string): Promise<void> {
  await apiRequest<unknown>(`/jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" });
}
