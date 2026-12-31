export const ANALYTICS_PROXY_BASE = "/api/analytics";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = message;
  }
}

export function runPath(runId: string, suffix: string): string {
  return `/process-mining/runs/${encodeURIComponent(runId)}${suffix}`;
}

type QueryValue = string | number | boolean | null | undefined;

export function withQuery(
  path: string,
  params: Record<string, QueryValue>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const serialized = search.toString();
  return serialized ? `${path}?${serialized}` : path;
}

async function readErrorDetail(response: Response): Promise<string> {
  const contentType = response.headers.get("content-type") ?? "";
  try {
    if (contentType.includes("application/json")) {
      const body: unknown = await response.json();
      if (
        body &&
        typeof body === "object" &&
        "detail" in body &&
        typeof (body as { detail: unknown }).detail === "string"
      ) {
        return (body as { detail: string }).detail;
      }
    } else {
      const text = (await response.text()).trim();
      if (text.length > 0 && text.length < 300) return text;
    }
  } catch {
    // Fall through to the status-based message.
  }
  return defaultErrorMessage(response.status);
}

export function defaultErrorMessage(status: number): string {
  switch (status) {
    case 0:
      return "The dashboard proxy could not be reached. Check that the Next.js server is running.";
    case 401:
      return "The analytics token was rejected. Confirm the frontend and FastAPI tokens match.";
    case 404:
      return "The requested approved run or route was not found.";
    case 409:
      return "The published report bundle is invalid or missing an artifact.";
    case 422:
      return "The API rejected the query parameters. Check pagination and filter values.";
    case 502:
      return "The analytics API is unreachable. Confirm FastAPI is running at WORKFLOWIQ_API_URL.";
    case 503:
      return "Analytics is not configured. Set the required server environment variables.";
    default:
      return `The analytics API returned an error (HTTP ${status}).`;
  }
}

export async function fetchJson<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${ANALYTICS_PROXY_BASE}${path}`, {
      method: "GET",
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(defaultErrorMessage(0), 0);
  }

  if (!response.ok) {
    const detail = await readErrorDetail(response);
    throw new ApiError(detail, response.status);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("The analytics API returned a malformed response.", 502);
  }
}

export async function fetchSvgBlob(
  path: string,
  signal?: AbortSignal,
): Promise<Blob> {
  let response: Response;
  try {
    response = await fetch(`${ANALYTICS_PROXY_BASE}${path}`, {
      method: "GET",
      cache: "no-store",
      headers: { Accept: "image/svg+xml" },
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(defaultErrorMessage(0), 0);
  }

  if (!response.ok) {
    const detail = await readErrorDetail(response);
    throw new ApiError(detail, response.status);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("image/svg+xml")) {
    throw new ApiError("The API returned an unexpected visualization format.", 502);
  }
  return response.blob();
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof Error) return new ApiError(error.message, 0);
  return new ApiError("An unexpected error occurred.", 0);
}

export async function fetchPrediction<T>(
  action: "model" | "prefix", init?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/predictions/${action}`, { cache: "no-store", ...init });
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError(defaultErrorMessage(0), 0);
  }
  if (!response.ok) {
    throw new ApiError(await readErrorDetail(response), response.status);
  }
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("The prediction API returned a malformed response.", 502);
  }
}
