import type { TranscribeResponse } from "@/types/api";

import { apiUpload, apiUrl } from "./api";

/**
 * POST /stt/transcribe — uploads the audio; the server detects the language, transcribes it
 * and, when a target language is given, translates the transcript. Answers when all is done.
 */
export function transcribeAudio(
  file: File,
  options: { targetLanguage?: string | null } = {},
  transport: { onUploadProgress?: (fraction: number) => void; signal?: AbortSignal } = {},
): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("file", file, file.name);
  if (options.targetLanguage) form.append("target_language", options.targetLanguage);
  return apiUpload<TranscribeResponse>("/stt/transcribe", form, {
    ...(transport.onUploadProgress ? { onProgress: transport.onUploadProgress } : {}),
    signal: transport.signal,
  });
}

/** GET /stt/transcriptions/{id}/download — link to a saved transcript as a .txt file. */
export function transcriptDownloadUrl(
  id: string,
  variant: "final" | "original" | "translated" = "final",
): string {
  return apiUrl(`/stt/transcriptions/${encodeURIComponent(id)}/download`, { variant });
}
