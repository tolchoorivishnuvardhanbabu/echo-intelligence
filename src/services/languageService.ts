import { sortLanguages } from "@/config/languages";
import type { SttLanguagesResponse, TtsLanguagesResponse } from "@/types/api";

import { apiRequest } from "./api";

/** GET /stt/languages — languages the loaded models can transcribe and translate into. */
export async function fetchSttLanguages(signal?: AbortSignal): Promise<SttLanguagesResponse> {
  const body = await apiRequest<Partial<SttLanguagesResponse> | null>("/stt/languages", { signal });
  return {
    languages: sortLanguages(Array.isArray(body?.languages) ? body.languages : []),
    translation_engines: Array.isArray(body?.translation_engines) ? body.translation_engines : [],
  };
}

/** GET /tts/languages — languages and voices the loaded speech model can speak. */
export async function fetchTtsLanguages(signal?: AbortSignal): Promise<TtsLanguagesResponse> {
  const body = await apiRequest<Partial<TtsLanguagesResponse> | null>("/tts/languages", { signal });
  return {
    model: typeof body?.model === "string" ? body.model : "",
    languages: sortLanguages(Array.isArray(body?.languages) ? body.languages : []),
    formats: Array.isArray(body?.formats) ? body.formats : [],
    max_characters: typeof body?.max_characters === "number" ? body.max_characters : 0,
  };
}
