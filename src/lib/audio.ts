/** Audio upload rules and small formatting helpers. */

export const ACCEPTED_AUDIO_EXTENSIONS = ["mp3", "wav", "m4a", "aac", "ogg"] as const;

/** Value for the file input's accept attribute. */
export const AUDIO_ACCEPT = ACCEPTED_AUDIO_EXTENSIONS.map((ext) => `.${ext}`).join(",");

/** The backend's default upload limit (MAX_UPLOAD_MB). The server has the final say. */
export const MAX_UPLOAD_MB = 100;

export const MAX_TTS_CHARS = 5000;

export function fileExtension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot === -1 ? "" : name.slice(dot + 1).toLowerCase();
}

export type AudioValidation = { ok: true } | { ok: false; message: string };

export function validateAudioFile(
  file: { name: string; size: number },
  maxUploadMb: number = MAX_UPLOAD_MB,
): AudioValidation {
  const ext = fileExtension(file.name);
  if (!(ACCEPTED_AUDIO_EXTENSIONS as readonly string[]).includes(ext)) {
    return {
      ok: false,
      message: `"${file.name}" is not a supported format. Use MP3, WAV, M4A, AAC or OGG.`,
    };
  }
  if (file.size === 0) return { ok: false, message: `"${file.name}" is empty.` };
  if (file.size > maxUploadMb * 1024 * 1024) {
    return { ok: false, message: `"${file.name}" is larger than ${maxUploadMb} MB.` };
  }
  return { ok: true };
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatClock(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const whole = Math.floor(seconds);
  const mins = Math.floor(whole / 60);
  const secs = String(whole % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

/** A length of time in plain words: "4.2 s", "1 min 05 s". */
export function formatDuration(seconds: number | null | undefined): string {
  if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0) return "—";
  if (seconds < 60) return `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} s`;
  const mins = Math.floor(seconds / 60);
  const secs = String(Math.round(seconds % 60)).padStart(2, "0");
  return `${mins} min ${secs} s`;
}
