import { normalizeLanguages } from "@/config/languages";
import type { Language, LanguageCapability } from "@/types/api";

import { apiRequest } from "./api";

/** GET /languages — the capability matrix: which languages each feature supports. */
export async function fetchLanguages(signal?: AbortSignal): Promise<Language[]> {
  const body = await apiRequest<LanguageCapability[] | { languages?: LanguageCapability[] } | null>(
    "/languages",
    { signal },
  );
  const list = Array.isArray(body) ? body : (body?.languages ?? []);
  return normalizeLanguages(Array.isArray(list) ? list : []);
}
