import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useHydrated } from "@tanstack/react-router";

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

/**
 * A page that is still being hydrated must render exactly what the server sent, which is the
 * "no answer yet" state. Another part of the page may already have fetched the same data, so
 * until hydration ends each read uses a separate, disabled key that never holds data.
 */
function useClientRead(key: readonly unknown[]) {
  const hydrated = useHydrated();
  return { queryKey: hydrated ? key : [...key, "before-hydration"], enabled: hydrated };
}

export function useHealth() {
  const base = useApiBase();
  const read = useClientRead(["health", base]);
  return useQuery({
    ...read,
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: 15_000,
    retry: false,
  });
}

export function useSttLanguages() {
  const base = useApiBase();
  const read = useClientRead(["stt-languages", base]);
  return useQuery({
    ...read,
    queryFn: ({ signal }) => fetchSttLanguages(signal),
    staleTime: 60_000,
    retry: false,
  });
}

export function useTtsLanguages() {
  const base = useApiBase();
  const read = useClientRead(["tts-languages", base]);
  return useQuery({
    ...read,
    queryFn: ({ signal }) => fetchTtsLanguages(signal),
    staleTime: 60_000,
    retry: false,
  });
}

export function useHistory(kind: HistoryKind | undefined, limit: number, offset: number) {
  const base = useApiBase();
  const read = useClientRead(["history", base, kind ?? "all", limit, offset]);
  return useQuery({
    ...read,
    queryFn: ({ signal }) => listHistory({ kind, limit, offset }, signal),
    placeholderData: keepPreviousData,
    retry: false,
  });
}
