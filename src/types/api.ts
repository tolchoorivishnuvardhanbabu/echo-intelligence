/** Types mirroring the FastAPI backend schemas (base path /api/v1). */

export type JobType = "stt" | "tts";
export type JobStatus = "queued" | "processing" | "completed" | "failed" | "cancelled";
export type AudioFormat = "wav" | "mp3";

/** One row of GET /languages, as the backend sends it. */
export interface LanguageCapability {
  code: string;
  name: string;
  native_name?: string | null;
  stt: boolean;
  translate: boolean;
  tts: boolean;
  tts_voices?: number | null;
}

/** A language the backend reports, normalized for the UI. */
export interface Language {
  code: string;
  name: string;
  nativeName: string;
  stt: boolean;
  translate: boolean;
  tts: boolean;
  ttsVoices: number;
  rtl: boolean;
}

export type LanguageFeature = "stt" | "translate" | "tts";

export interface JobBase {
  job_id: string;
  status: JobStatus;
  progress?: number | null;
  stage?: string | null;
  error_code?: string | null;
  error_message?: string | null;
  error?: { code?: string; message?: string } | null;
}

export interface TranscriptSegment {
  start: number;
  end: number;
  text: string;
}

export interface SttJob extends JobBase {
  detected_language?: string | null;
  language_probability?: number | null;
  duration_sec?: number | null;
  model?: string | null;
  transcript?: { text: string; segments?: TranscriptSegment[] } | null;
  translation?: { target_language: string; text: string; model?: string | null } | null;
  timings_ms?: Record<string, number> | null;
}

export interface TtsJob extends JobBase {
  audio_file_id?: string | null;
  duration_sec?: number | null;
  download_url?: string | null;
}

export interface SttJobOptions {
  /** Canonical code of the language to translate into; empty keeps the original language. */
  targetLanguage: string;
}

export interface TtsJobRequest {
  text: string;
  language: string;
  speed: number;
  format: AudioFormat;
}

export interface JobSummary {
  id: string;
  type: JobType;
  status: JobStatus;
  stage: string | null;
  progress: number | null;
  params: Record<string, unknown>;
  errorMessage: string | null;
  createdAt: string | null;
  completedAt: string | null;
}

export interface JobListPage {
  items: JobSummary[];
  nextCursor: string | null;
}

export interface ServerHealth {
  /** GET /health answered. */
  online: boolean;
  /** GET /health/ready answered with success: database and models are ready. */
  ready: boolean;
  /** Simple values from the readiness response (for example the device), for display. */
  details: Array<{ label: string; value: string }>;
}
