/**
 * Central HTTP client for the FastAPI backend. Every service goes through this file,
 * so the base address and error handling live in one place.
 */

export const API_PREFIX = "/api";

/** Deployment-configured address; never read a visitor-saved URL or guess a server. */
export function getDefaultApiBaseUrl(): string {
  const fromEnv: unknown = import.meta.env["VITE_API_BASE_URL"];
  return typeof fromEnv === "string" && fromEnv.trim() !== "" ? fromEnv.trim() : "";
}

/** The server address in use, without a trailing slash or the /api prefix. */
export function getApiBaseUrl(): string {
  const configured = getDefaultApiBaseUrl();
  const trimmed = configured.replace(/\/+$/, "");
  return trimmed.endsWith(API_PREFIX) ? trimmed.slice(0, -API_PREFIX.length) : trimmed;
}

function requireApiBaseUrl(): string {
  const base = getApiBaseUrl();
  try {
    const url = new URL(base);
    if ((url.protocol === "https:" || url.protocol === "http:") && !url.username && !url.password && !url.search && !url.hash) return base;
  } catch {
    // Missing or malformed deployment configuration must never become a relative request.
  }
  throw new ApiError(
    "The speech server connection is not configured. The application owner must set VITE_API_BASE_URL to a valid server address and republish. Visitors do not need to enter a URL.",
    { code: "API_CONFIGURATION_ERROR", status: 0 },
  );
}

type Query = Record<string, string | number | undefined | null>;

export function apiUrl(path: string, query?: Query): string {
  const url = `${requireApiBaseUrl()}${API_PREFIX}${path.startsWith("/") ? path : `/${path}`}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const search = params.toString();
  return search ? `${url}?${search}` : url;
}

/** Makes a link the backend returned (absolute, /api/..., or relative to it) fetchable. */
export function resolveApiUrl(pathOrUrl: string): string {
  const base = requireApiBaseUrl();
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  if (pathOrUrl.startsWith(`${API_PREFIX}/`)) return `${base}${pathOrUrl}`;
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
  INVALID_AUDIO: "This file could not be read as audio.",
  DEPENDENCY_MISSING: "The server is missing FFmpeg, which it needs to read audio.",
  NOT_FOUND: "This item no longer exists on the server.",
  VALIDATION_ERROR: "The server did not accept this request.",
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
  const headers: Record<string, string> = { Accept: "application/json" };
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

/** JSON request to an API path such as "/health". Resolves to null for empty responses. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await send(apiUrl(path, options.query), options);
  return parseJson(await response.text()) as T;
}

/** Downloads a file from a link the backend returned or an API path. */
export async function apiBlob(pathOrUrl: string, signal?: AbortSignal): Promise<Blob> {
  const headers = { Accept: "*/*" };
  const url = resolveApiUrl(pathOrUrl);
  let response: Response;
  try {
    response = await fetch(url, signal ? { headers, signal } : { headers });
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
