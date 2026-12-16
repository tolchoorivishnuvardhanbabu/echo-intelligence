import type { ServerHealth } from "@/types/api";

import { ApiError, apiRequest } from "./api";

function describe(body: unknown): ServerHealth["details"] {
  if (typeof body !== "object" || body === null) return [];
  const details: ServerHealth["details"] = [];
  for (const [key, value] of Object.entries(body as Record<string, unknown>)) {
    if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
      details.push({ label: key.replace(/_/g, " "), value: String(value) });
    }
  }
  return details;
}

/** GET /health and /health/ready. Rejects only when the server cannot be reached at all. */
export async function checkServerHealth(signal?: AbortSignal): Promise<ServerHealth> {
  await apiRequest<unknown>("/health", { signal });
  try {
    const ready = await apiRequest<unknown>("/health/ready", { signal });
    return { online: true, ready: true, details: describe(ready) };
  } catch (error) {
    if (error instanceof ApiError && error.code !== "NETWORK_ERROR") {
      return { online: true, ready: false, details: describe(error.details) };
    }
    throw error;
  }
}
