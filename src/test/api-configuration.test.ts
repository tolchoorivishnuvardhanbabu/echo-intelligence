import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiBlob, apiUpload, apiUrl, getApiBaseUrl, resolveApiUrl } from "@/services/api";
import { fetchHealth } from "@/services/healthService";
import { listHistory } from "@/services/historyService";
import { fetchSttLanguages, fetchTtsLanguages } from "@/services/languageService";
import { transcriptDownloadUrl } from "@/services/sttService";
import { generateSpeech } from "@/services/ttsService";

beforeEach(() => {
  vi.stubEnv("VITE_API_BASE_URL", "https://speech.example.org/");
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

describe("Automatic API configuration", () => {
  it("uses the deployment address without user settings", () => {
    expect(getApiBaseUrl()).toBe("https://speech.example.org");
    expect(apiUrl("/health")).toBe("https://speech.example.org/api/health");
  });

  it("ignores a previously saved manual address", () => {
    window.localStorage.setItem("speech-intelligence:settings", JSON.stringify({ apiBaseUrl: "https://old.example.org" }));
    expect(getApiBaseUrl()).toBe("https://speech.example.org");
  });

  it("normalizes a configured /api suffix without changing endpoint paths", () => {
    vi.stubEnv("VITE_API_BASE_URL", " https://speech.example.org/api/// ");
    expect(apiUrl("/stt/transcribe")).toBe("https://speech.example.org/api/stt/transcribe");
    expect(apiUrl("/translate")).toBe("https://speech.example.org/api/translate");
  });

  it.each([undefined, "", "   ", "not-a-url", "ftp://speech.example.org"])("rejects missing or invalid configuration (%s) without sending requests", async (value) => {
    vi.stubEnv("VITE_API_BASE_URL", value);
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    expect(() => apiUrl("/health")).toThrow("VITE_API_BASE_URL");
    await expect(fetchHealth()).rejects.toMatchObject({ code: "API_CONFIGURATION_ERROR" });
    await expect(apiBlob("/api/tts/audio/test.wav")).rejects.toMatchObject({ code: "API_CONFIGURATION_ERROR" });
    await expect(apiUpload("/stt/transcribe", new FormData())).rejects.toMatchObject({ code: "API_CONFIGURATION_ERROR" });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("uses the supplied public backend for every endpoint", () => {
    vi.stubEnv("VITE_API_BASE_URL", "https://atom-satisfaction-import-newspaper.trycloudflare.com");
    for (const path of ["/health", "/stt/transcribe", "/translate", "/tts/generate", "/history"]) {
      expect(apiUrl(path)).toBe(`https://atom-satisfaction-import-newspaper.trycloudflare.com/api${path}`);
    }
  });

  it("keeps audio and transcript download addresses on the configured server", () => {
    expect(resolveApiUrl("/api/tts/audio/test.wav")).toBe("https://speech.example.org/api/tts/audio/test.wav");
    expect(transcriptDownloadUrl("test")).toBe("https://speech.example.org/api/stt/transcriptions/test/download?variant=final");
  });

  it("sends health, language, speech and history requests to the same configured server", async () => {
    // Reject transport rather than fabricating server or AI output.
    const fetch = vi.fn().mockRejectedValue(new TypeError("Test transport unavailable"));
    vi.stubGlobal("fetch", fetch);
    await Promise.allSettled([
      fetchHealth(), fetchSttLanguages(), fetchTtsLanguages(),
      generateSpeech({ text: "Connection test", language: "en", format: "wav", voice: { speed: "normal" } }),
      listHistory(),
    ]);
    expect(fetch.mock.calls.map(([url]) => url)).toEqual([
      "https://speech.example.org/api/health",
      "https://speech.example.org/api/stt/languages",
      "https://speech.example.org/api/tts/languages",
      "https://speech.example.org/api/tts/generate",
      "https://speech.example.org/api/history?limit=20&offset=0",
    ]);
  });
});
