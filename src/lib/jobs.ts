import { getLanguageName } from "@/config/languages";
import type { JobStatus, JobSummary } from "@/types/api";

const STAGE_LABELS: Record<string, string> = {
  queued: "Waiting in the queue",
  preprocessing: "Preparing the audio",
  detecting_language: "Detecting the spoken language",
  transcribing: "Transcribing speech",
  translating: "Translating",
  normalizing: "Preparing the text",
  synthesizing: "Generating speech",
  postprocessing: "Finishing the audio",
};

export function stageLabel(status: JobStatus, stage: string | null | undefined): string {
  if (status === "queued") return STAGE_LABELS["queued"] ?? "Queued";
  if (stage) {
    return STAGE_LABELS[stage] ?? stage.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  }
  return "Processing";
}

export const STATUS_LABELS: Record<JobStatus, string> = {
  queued: "Queued",
  processing: "Processing",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

/** Job progress as a whole percent, or null when the server has not reported any. */
export function progressPercent(progress: number | null | undefined): number | null {
  if (typeof progress !== "number" || !Number.isFinite(progress)) return null;
  return Math.round(Math.min(1, Math.max(0, progress)) * 100);
}

export function describeJob(job: JobSummary): string {
  const param = (key: string) => {
    const value = job.params[key];
    return typeof value === "string" && value !== "" ? value : null;
  };
  if (job.type === "stt") {
    const target = param("target_language");
    return target ? `Transcription, translated to ${getLanguageName(target)}` : "Transcription";
  }
  const language = param("language");
  return language ? `Speech in ${getLanguageName(language)}` : "Generated speech";
}
