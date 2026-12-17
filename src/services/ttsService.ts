import type { TtsRequest, TtsResponse } from "@/types/api";

import { apiBlob, apiRequest, resolveApiUrl } from "./api";

/** POST /tts/generate — generates speech and answers with a link to the audio file. */
export function generateSpeech(request: TtsRequest, signal?: AbortSignal): Promise<TtsResponse> {
  return apiRequest<TtsResponse>("/tts/generate", { method: "POST", body: request, signal });
}

/** Address of generated audio for an <audio> element (GET /tts/audio/{name}, seekable). */
export function ttsAudioUrl(result: Pick<TtsResponse, "audio_url">): string {
  return resolveApiUrl(result.audio_url);
}

/** Fetches generated audio as a file to save (GET /tts/audio/{name}?download=1). */
export function fetchTtsAudio(
  result: Pick<TtsResponse, "audio_url">,
  signal?: AbortSignal,
): Promise<Blob> {
  const separator = result.audio_url.includes("?") ? "&" : "?";
  return apiBlob(`${result.audio_url}${separator}download=1`, signal);
}
