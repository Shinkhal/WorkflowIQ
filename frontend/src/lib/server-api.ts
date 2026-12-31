const UPSTREAM_TIMEOUT_MS = 20_000;

export function jsonError(status: number, detail: string): Response {
  return Response.json(
    { detail },
    {
      status,
      headers: { "Cache-Control": "no-store" },
    },
  );
}

export async function forwardOperatorRequest(path: string, body?: ArrayBuffer): Promise<Response> {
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
  const upstreamUrl = `${baseUrl}/api/v1/${path}`;

  let upstream: Response;
  try {
    upstream = await fetch(upstreamUrl, {
      method: body === undefined ? "GET" : "POST",
      body,
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/json, image/svg+xml",
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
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

  const payload = await upstream.arrayBuffer();
  return new Response(payload, { status: upstream.status, headers });
}
