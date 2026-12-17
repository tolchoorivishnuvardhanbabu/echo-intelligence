import type { HistoryKind, HistoryResponse } from "@/types/api";

import { apiRequest } from "./api";

/** GET /history — past transcriptions and generated speech, newest first. */
export async function listHistory(
  query: { kind?: HistoryKind | undefined; limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<HistoryResponse> {
  const limit = query.limit ?? 20;
  const offset = query.offset ?? 0;
  const body = await apiRequest<Partial<HistoryResponse> | null>("/history", {
    query: { kind: query.kind, limit, offset },
    signal,
  });
  return {
    items: Array.isArray(body?.items) ? body.items : [],
    total: typeof body?.total === "number" ? body.total : 0,
    limit,
    offset,
  };
}

/** DELETE /history/{id} — removes an entry and, for speech, its audio file. */
export async function deleteHistoryItem(id: string): Promise<void> {
  await apiRequest<unknown>(`/history/${encodeURIComponent(id)}`, { method: "DELETE" });
}
