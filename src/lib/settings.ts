import { useSyncExternalStore } from "react";

import type { AudioFormat, SpeechSpeed } from "@/types/api";

export interface Settings {
  /** Address of the FastAPI server; empty uses VITE_API_BASE_URL or http://localhost:8000. */
  apiBaseUrl: string;
  /** Preselected output language on Speech-to-Text; empty keeps the original language. */
  defaultTargetLanguage: string;
  /** Preselected language on Text-to-Speech. */
  defaultTtsLanguage: string;
  ttsFormat: AudioFormat;
  ttsSpeed: SpeechSpeed;
}

export const DEFAULT_SETTINGS: Settings = {
  apiBaseUrl: "",
  defaultTargetLanguage: "",
  defaultTtsLanguage: "",
  ttsFormat: "mp3",
  ttsSpeed: "normal",
};

const STORAGE_KEY = "speech-intelligence:settings";
const listeners = new Set<() => void>();
let cached: Settings | null = null;

function read(): Settings {
  if (typeof window === "undefined") return DEFAULT_SETTINGS;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<Record<keyof Settings, unknown>>;
    const text = (value: unknown, fallback: string) =>
      typeof value === "string" ? value : fallback;
    return {
      apiBaseUrl: text(parsed.apiBaseUrl, ""),
      defaultTargetLanguage: text(parsed.defaultTargetLanguage, ""),
      defaultTtsLanguage: text(parsed.defaultTtsLanguage, ""),
      ttsFormat: parsed.ttsFormat === "wav" ? "wav" : "mp3",
      ttsSpeed: parsed.ttsSpeed === "slow" || parsed.ttsSpeed === "fast" ? parsed.ttsSpeed : "normal",
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function getSettings(): Settings {
  if (typeof window === "undefined") return DEFAULT_SETTINGS;
  cached ??= read();
  return cached;
}

export function updateSettings(patch: Partial<Settings>): void {
  cached = { ...getSettings(), ...patch };
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(cached));
  } catch {
    // Storage can be unavailable (private mode); the setting still applies for this visit.
  }
  listeners.forEach((listener) => listener());
}

export function resetSettings(): void {
  updateSettings(DEFAULT_SETTINGS);
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useSettings(): Settings {
  return useSyncExternalStore(subscribe, getSettings, () => DEFAULT_SETTINGS);
}
