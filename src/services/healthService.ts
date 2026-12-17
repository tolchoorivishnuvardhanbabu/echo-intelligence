import type { HealthResponse } from "@/types/api";

import { apiRequest } from "./api";

/** GET /health — server status, loaded models and limits. Rejects when it cannot be reached. */
export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { signal });
}
