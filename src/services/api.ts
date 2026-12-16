import { getSettings } from "@/lib/settings";

/**
 * Central HTTP client for the FastAPI backend. Every service goes through this file,
 * so the base address, the API key header and error handling live in one place.
 */

export const API_PREFIX = "/api/v1";
const FALLBACK_BASE_URL = "http://localhost:8000";

/** Address used when Settings holds none: VITE_API_BASE_URL, then localhost:8000. */
export function getDefaultApiBaseUrl(): string {
  const fromEnv: unknown = import.meta.env["VITE_API_BASE_URL"];
  return typeof fromEnv === "string" && fromEnv.trim() !== "" ? fromEnv.trim() : FALLBACK_BASE_URL;
}

/** The server address in use, without a trailing slash or the /api/v1 prefix. */
export function getApiBaseUrl(): string {
  const configured = getSettings().apiBaseUrl.trim() || getDefaultApiBaseUrl();
  const trimmed = configured.replace(/\/+$/, "");
  return trimmed.endsWith(API_PREFIX) ? trimmed.slice(0, -API_PREFIX.length) : trimmed;
}

type Query = Record<string, string | number | undefined | null>;

export function apiUrl(path: string, query?: Query): string {
  const url = `${getApiBaseUrl()}${API_PREFIX}${path.startsWith("/") ? path : `/${path}`}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const search = params.toString();
  return search ? `${url}?${search}` : url;
}

/** Makes a link the backend returned (absolute, /api/v1/..., or relative to it) fetchable. */
export function resolveApiUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  if (pathOrUrl.startsWith(API_PREFIX)) return `${getApiBaseUrl()}${pathOrUrl}`;
  return apiUrl(pathOrUrl);
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: unknown;
  readonly requestId: string | null;

  constructor(
    message: string,
    options: { code: string; status: number; details?: unknown; requestId?: string | null },
  ) {
    super(message);
    this.name = "ApiError";
    this.code = options.code;
    this.status = options.status;
    this.details = options.details;
    this.requestId = options.requestId ?? null;
  }
}

/** Readable text for the error codes the backend defines, used when it sends no message. */
const CODE_MESSAGES: Record<string, string> = {
  UNSUPPORTED_AUDIO_FORMAT: "This audio format is not supported.",
  FILE_TOO_LARGE: "This file is larger than the server allows.",
  AUDIO_TOO_LONG: "This recording is longer than the server allows.",
  UNSUPPORTED_LANGUAGE: "The selected language is not supported.",
  NO_SPEECH_DETECTED: "No speech was found in this audio.",
  MODEL_UNAVAILABLE: "The speech model is not available right now. Try again shortly.",
  QUEUE_FULL: "The server is busy. Try again in a moment.",
  JOB_NOT_FOUND: "This job no longer exists on the server.",
  INTERNAL_ERROR: "The server ran into a problem.",
};

export function messageForCode(code: string | null | undefined, fallback?: string | null): string {
  return fallback || (code ? CODE_MESSAGES[code] : undefined) || "Something went wrong.";
}

function networkError(): ApiError {
  return new ApiError(
    `Can't reach the speech server at ${getApiBaseUrl()}. Check that it is running and accepts requests from this site.`,
    { code: "NETWORK_ERROR", status: 0 },
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseJson(text: string): unknown {
  if (text === "") return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

/** Builds an ApiError from the backend's error envelope, or FastAPI's default `detail` shape. */
function toApiError(status: number, body: unknown): ApiError {
  if (isRecord(body) && isRecord(body["error"])) {
    const error = body["error"];
    const code = typeof error["code"] === "string" ? error["code"] : `HTTP_${status}`;
    const message = typeof error["message"] === "string" ? error["message"] : null;
    return new ApiError(messageForCode(code, message), {
      code,
      status,
      details: error["details"],
      requestId: typeof error["request_id"] === "string" ? error["request_id"] : null,
    });
  }
  let message: string | null = null;
  if (isRecord(body)) {
    const detail = body["detail"];
    if (typeof detail === "string") message = detail;
    else if (Array.isArray(detail) && isRecord(detail[0]) && typeof detail[0]["msg"] === "string") {
      message = detail[0]["msg"];
    }
  }
  return new ApiError(message ?? `The server answered with an error (${status}).`, {
    code: `HTTP_${status}`,
    status,
    details: body,
  });
}

function authHeaders(): Record<string, string> {
  const key = getSettings().apiKey.trim();
  return key ? { "X-API-Key": key } : {};
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

export function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : "Something went wrong.";
}

interface RequestOptions {
  method?: "GET" | "POST" | "DELETE";
  query?: Query;
  /** Sent as JSON. */
  body?: unknown;
  signal?: AbortSignal | undefined;
}

async function send(url: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json", ...authHeaders() };
  const init: RequestInit = { method: options.method ?? "GET", headers };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  if (options.signal) init.signal = options.signal;
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (error) {
    if (isAbortError(error)) throw error;
    throw networkError();
  }
  if (!response.ok) throw toApiError(response.status, parseJson(await response.text()));
  return response;
}

/** JSON request to an API path such as "/languages". Resolves to null for empty responses. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await send(apiUrl(path, options.query), options);
  return parseJson(await response.text()) as T;
}

/** Downloads a file from a link the backend returned or an API path. */
export async function apiBlob(pathOrUrl: string, signal?: AbortSignal): Promise<Blob> {
  const headers = { Accept: "*/*", ...authHeaders() };
  let response: Response;
  try {
    response = await fetch(resolveApiUrl(pathOrUrl), signal ? { headers, signal } : { headers });
  } catch (error) {
    if (isAbortError(error)) throw error;
    throw networkError();
  }
  if (!response.ok) throw toApiError(response.status, parseJson(await response.text()));
  return response.blob();
}

/** multipart/form-data upload that reports how much of the file has been sent (0–1). */
export function apiUpload<T>(
  path: string,
  form: FormData,
  options: { onProgress?: (fraction: number) => void; signal?: AbortSignal | undefined } = {},
): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl(path));
    xhr.setRequestHeader("Accept", "application/json");
    for (const [name, value] of Object.entries(authHeaders())) xhr.setRequestHeader(name, value);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) options.onProgress?.(event.loaded / event.total);
    };
    xhr.onload = () => {
      const body = parseJson(xhr.responseText);
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as T);
      else reject(toApiError(xhr.status, body));
    };
    xhr.onerror = () => reject(networkError());
    xhr.onabort = () => reject(new DOMException("The upload was cancelled.", "AbortError"));
    const signal = options.signal;
    if (signal) {
      if (signal.aborted) {
        reject(new DOMException("The upload was cancelled.", "AbortError"));
        return;
      }
      signal.addEventListener("abort", () => xhr.abort(), { once: true });
    }
    xhr.send(form);
  });
}
