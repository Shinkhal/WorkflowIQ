import type { NextRequest } from "next/server";

import { forwardOperatorRequest, jsonError } from "@/lib/server-api";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const MAX_BODY_BYTES = 512 * 1024;
type RouteContext = { params: Promise<{ action: string }> };

export async function GET(_request: NextRequest, context: RouteContext) {
  const { action } = await context.params;
  return action === "model"
    ? forwardOperatorRequest("predictions/model")
    : jsonError(404, "Unknown prediction route.");
}

export async function POST(request: NextRequest, context: RouteContext) {
  const { action } = await context.params;
  if (action !== "prefix") return jsonError(404, "Unknown prediction route.");
  const contentType = request.headers.get("content-type")?.split(";")[0]?.trim();
  if (contentType !== "application/json" || !request.body) {
    return jsonError(415, "Submit the observed prefix as JSON.");
  }

  const reader = request.body.getReader();
  const body = new Uint8Array(MAX_BODY_BYTES);
  let length = 0;
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      if (length + value.byteLength > MAX_BODY_BYTES) {
        await reader.cancel();
        return jsonError(413, "The submitted prefix is too large.");
      }
      body.set(value, length);
      length += value.byteLength;
    }
  } catch {
    return jsonError(400, "Could not read the submitted prefix.");
  } finally {
    reader.releaseLock();
  }
  return forwardOperatorRequest("predictions/prefix", body.buffer.slice(0, length));
}
