import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { useSettings } from "@/lib/settings";
import { getApiBaseUrl } from "@/services/api";
import { fetchHealth } from "@/services/healthService";
import { listHistory } from "@/services/historyService";
import { fetchSttLanguages, fetchTtsLanguages } from "@/services/languageService";
import type { HistoryKind } from "@/types/api";

/**
 * The speech server runs on the user's machine and its address lives in browser settings,
 * so these reads happen in the browser (not in route loaders). The address is part of every
 * key: changing it in Settings refetches everything.
 */
export function useApiBase(): string {
  useSettings();
  return getApiBaseUrl();
}

export function useHealth() {
  const base = useApiBase();
  return useQuery({
    queryKey: ["health", base],
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: 15_000,
    retry: false,
  });
}

export function useSttLanguages() {
  const base = useApiBase();
  return useQuery({
    queryKey: ["stt-languages", base],
    queryFn: ({ signal }) => fetchSttLanguages(signal),
    staleTime: 60_000,
    retry: false,
  });
}

export function useTtsLanguages() {
  const base = useApiBase();
  return useQuery({
    queryKey: ["tts-languages", base],
    queryFn: ({ signal }) => fetchTtsLanguages(signal),
    staleTime: 60_000,
    retry: false,
  });
}

export function useHistory(kind: HistoryKind | undefined, limit: number, offset: number) {
  const base = useApiBase();
  return useQuery({
    queryKey: ["history", base, kind ?? "all", limit, offset],
    queryFn: ({ signal }) => listHistory({ kind, limit, offset }, signal),
    placeholderData: keepPreviousData,
    retry: false,
  });
}
