import type { Language, LanguageCapability, LanguageFeature } from "@/types/api";

/**
 * Central language configuration shared by Speech-to-Text and Text-to-Speech.
 *
 * Which languages are *available* always comes from the backend capability matrix
 * (GET /languages). This file only holds display metadata and ordering, so a language
 * the selected models do not support is never offered as an option.
 */

interface LanguageMeta {
  name: string;
  nativeName: string;
  rtl?: boolean;
}

/** Languages the project launches with; they are listed first whenever the backend supports them. */
export const INITIAL_LANGUAGE_CODES = ["en", "hi", "te", "ta", "kn", "ml"] as const;

/** Display metadata, used when the backend omits a native name and to label jobs in History. */
export const LANGUAGE_META: Record<string, LanguageMeta> = {
  en: { name: "English", nativeName: "English" },
  hi: { name: "Hindi", nativeName: "हिन्दी" },
  te: { name: "Telugu", nativeName: "తెలుగు" },
  ta: { name: "Tamil", nativeName: "தமிழ்" },
  kn: { name: "Kannada", nativeName: "ಕನ್ನಡ" },
  ml: { name: "Malayalam", nativeName: "മലയാളം" },
  bn: { name: "Bengali", nativeName: "বাংলা" },
  mr: { name: "Marathi", nativeName: "मराठी" },
  gu: { name: "Gujarati", nativeName: "ગુજરાતી" },
  pa: { name: "Punjabi", nativeName: "ਪੰਜਾਬੀ" },
  or: { name: "Odia", nativeName: "ଓଡ଼ିଆ" },
  as: { name: "Assamese", nativeName: "অসমীয়া" },
  ur: { name: "Urdu", nativeName: "اردو", rtl: true },
  ne: { name: "Nepali", nativeName: "नेपाली" },
  es: { name: "Spanish", nativeName: "Español" },
  fr: { name: "French", nativeName: "Français" },
  de: { name: "German", nativeName: "Deutsch" },
  it: { name: "Italian", nativeName: "Italiano" },
  pt: { name: "Portuguese", nativeName: "Português" },
  ru: { name: "Russian", nativeName: "Русский" },
  ar: { name: "Arabic", nativeName: "العربية", rtl: true },
  he: { name: "Hebrew", nativeName: "עברית", rtl: true },
  fa: { name: "Persian", nativeName: "فارسی", rtl: true },
  zh: { name: "Chinese", nativeName: "中文" },
  ja: { name: "Japanese", nativeName: "日本語" },
  ko: { name: "Korean", nativeName: "한국어" },
  tr: { name: "Turkish", nativeName: "Türkçe" },
  vi: { name: "Vietnamese", nativeName: "Tiếng Việt" },
  id: { name: "Indonesian", nativeName: "Bahasa Indonesia" },
  nl: { name: "Dutch", nativeName: "Nederlands" },
};

function metaFor(code: string): LanguageMeta | undefined {
  return LANGUAGE_META[code] ?? LANGUAGE_META[code.split("-")[0] ?? code];
}

/** Human-readable name for a language code, for labels only (never for offering options). */
export function getLanguageName(code: string | null | undefined): string {
  if (!code) return "Unknown";
  return metaFor(code)?.name ?? code.toUpperCase();
}

export function isRtlLanguage(code: string | null | undefined): boolean {
  return code ? (metaFor(code)?.rtl ?? false) : false;
}

function rank(code: string): number {
  const index = (INITIAL_LANGUAGE_CODES as readonly string[]).indexOf(code);
  return index === -1 ? INITIAL_LANGUAGE_CODES.length : index;
}

/** Turns the backend capability matrix into the list the UI uses, launch languages first. */
export function normalizeLanguages(capabilities: LanguageCapability[]): Language[] {
  const seen = new Set<string>();
  const languages: Language[] = [];
  for (const item of capabilities) {
    if (!item || typeof item.code !== "string" || item.code === "" || seen.has(item.code)) continue;
    seen.add(item.code);
    const meta = metaFor(item.code);
    const name = item.name || meta?.name || item.code.toUpperCase();
    languages.push({
      code: item.code,
      name,
      nativeName: item.native_name || meta?.nativeName || name,
      stt: item.stt === true,
      translate: item.translate === true,
      tts: item.tts === true,
      ttsVoices: typeof item.tts_voices === "number" ? item.tts_voices : 0,
      rtl: meta?.rtl ?? false,
    });
  }
  return languages.sort(
    (a, b) => rank(a.code) - rank(b.code) || a.name.localeCompare(b.name, "en"),
  );
}

/** Only the languages the backend supports for one feature. */
export function languagesWith(languages: Language[], feature: LanguageFeature): Language[] {
  return languages.filter((language) => language[feature]);
}
