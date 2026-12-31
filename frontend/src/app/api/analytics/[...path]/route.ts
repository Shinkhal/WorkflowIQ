import { NextRequest } from "next/server";

import { forwardOperatorRequest, jsonError } from "@/lib/server-api";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;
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

  const upstreamPath = path.map(encodeURIComponent).join("/");
  return forwardOperatorRequest(`${upstreamPath}${request.nextUrl.search}`);
}
