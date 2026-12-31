import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;
const UPSTREAM_TIMEOUT_MS = 20_000;

function jsonError(status: number, detail: string): Response {
  return Response.json(
    { detail },
    {
      status,
      headers: { "Cache-Control": "no-store" },
    },
  );
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<Response> {
  const { path } = await context.params;

  // Only expose the read-only, report-backed process-mining API.
  if (
    !Array.isArray(path) ||
    path.length < 2 ||
    path[0] !== "process-mining" ||
    path[1] !== "runs" ||
    !path.every((segment) => SEGMENT.test(segment))
  ) {
    return jsonError(404, "Unknown analytics route");
  }

  const token = process.env.WORKFLOWIQ_ANALYTICS_TOKEN?.trim();
  if (!token) {
    return jsonError(
      503,
      "Analytics proxy is not configured. Set WORKFLOWIQ_ANALYTICS_TOKEN in the frontend server environment.",
    );
  }

  const baseUrl = (
    process.env.WORKFLOWIQ_API_URL?.trim() || "http://127.0.0.1:8000"
  ).replace(/\/+$/, "");
  const upstreamUrl = `${baseUrl}/api/v1/${path
    .map((segment) => encodeURIComponent(segment))
    .join("/")}${request.nextUrl.search}`;

  let upstream: Response;
  try {
    upstream = await fetch(upstreamUrl, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/json, image/svg+xml",
      },
      cache: "no-store",
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });
  } catch {
    return jsonError(
      502,
      "Analytics API is unreachable. Check WORKFLOWIQ_API_URL and that the FastAPI service is running.",
    );
  }

  const headers = new Headers({ "Cache-Control": "no-store" });
  const contentType = upstream.headers.get("content-type");
  if (contentType) headers.set("Content-Type", contentType);

  if (contentType?.includes("image/svg+xml")) {
    for (const name of [
      "content-security-policy",
      "x-content-type-options",
      "content-disposition",
    ]) {
      const value = upstream.headers.get(name);
      if (value) headers.set(name, value);
    }
  }

  const body = await upstream.arrayBuffer();
  return new Response(body, { status: upstream.status, headers });
}
