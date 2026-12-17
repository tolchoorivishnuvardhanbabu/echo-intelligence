/** Types mirroring the FastAPI backend schemas in backend/app/schemas.py (base path /api). */

export type AudioFormat = "wav" | "mp3";
export type SpeechSpeed = "slow" | "normal" | "fast";
export type HistoryKind = "stt" | "tts";

export interface LanguageInfo {
  code: string;
  name: string;
  native_name: string;
}

// ----- Speech-to-text -----

/** One row of GET /stt/languages. */
export interface SttLanguage extends LanguageInfo {
  /** Speech in this language can be transcribed. */
  stt: boolean;
  /** Transcripts can be translated into this language. */
  translate: boolean;
}

export interface SttLanguagesResponse {
  languages: SttLanguage[];
  translation_engines: string[];
}

export interface TranscriptSegment {
  start: number;
  end: number;
  text: string;
}

export type TranslationStatus =
  | "translated"
  | "skipped_same_language"
  | "not_requested"
  | "unavailable";

/** Response of POST /stt/transcribe. */
export interface TranscribeResponse {
  id: string;
  filename: string;
  original_transcription: string;
  detected_source_language: LanguageInfo;
  language_probability: number;
  low_confidence: boolean;
  target_language: LanguageInfo | null;
  translated_transcription: string | null;
  translation_status: TranslationStatus;
  translation_message?: string | null;
  /** The translation when there is one, otherwise the original. */
  final_text: string;
  segments: TranscriptSegment[];
  audio_duration_seconds: number;
  processing_duration_seconds: number;
  timings_ms: Record<string, number>;
  stt_model: string;
  translation_model: string | null;
  created_at: string;
}

// ----- Text-to-speech -----

export interface TtsVoice {
  id: string;
  name: string;
  gender: "female" | "male";
}

/** One row of GET /tts/languages. */
export interface TtsLanguage extends LanguageInfo {
  voices: TtsVoice[];
}

export interface TtsLanguagesResponse {
  model: string;
  languages: TtsLanguage[];
  formats: string[];
  max_characters: number;
}

/** Body of POST /tts/generate. */
export interface TtsRequest {
  text: string;
  language: string;
  format?: AudioFormat;
  voice?: { voice?: string; speed?: SpeechSpeed };
}

export interface TtsResponse {
  id: string;
  /** Relative URL of the generated audio; add ?download=1 for a file download. */
  audio_url: string;
  audio_format: AudioFormat;
  mime_type: string;
  language: LanguageInfo;
  voice: TtsVoice | null;
  speed: string;
  text: string;
  characters: number;
  chunks: number;
  sample_rate: number;
  audio_duration_seconds: number;
  processing_duration_seconds: number;
  model: string;
  created_at: string;
}

// ----- System -----

/** Response of GET /health. */
export interface HealthResponse {
  status: "ok";
  /** False when something the server needs (FFmpeg) is missing. */
  ready: boolean;
  version: string;
  device: string;
  compute_type: string;
  ffmpeg: boolean;
  stt: { engine?: string; model?: string; loaded?: boolean };
  translation: { engines?: string[] };
  tts: { model?: string; loaded?: boolean; device?: string };
  limits: {
    max_upload_mb?: number;
    max_audio_minutes?: number;
    max_tts_characters?: number;
    audio_formats?: string[];
  };
}

export type HistoryItem =
  | { id: string; kind: "stt"; created_at: string; data: TranscribeResponse }
  | { id: string; kind: "tts"; created_at: string; data: TtsResponse };

/** Response of GET /history. */
export interface HistoryResponse {
  items: HistoryItem[];
  total: number;
  limit: number;
  offset: number;
}
