import { timingSafeEqual } from "node:crypto";
import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const username = process.env.WORKFLOWIQ_DASHBOARD_USER;
  const password = process.env.WORKFLOWIQ_DASHBOARD_PASSWORD;

  if (process.env.NODE_ENV === "development" && !username && !password) {
    return NextResponse.next();
  }

  const backendToken = process.env.WORKFLOWIQ_ANALYTICS_TOKEN?.trim();
  if (!username || username.includes(":") || !password || password.length < 16 || password === backendToken) {
    return new NextResponse("Dashboard access has not been configured.", {
      status: 503,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const expected = Buffer.from(`Basic ${Buffer.from(`${username}:${password}`).toString("base64")}`);
  const supplied = Buffer.from(request.headers.get("authorization") ?? "");
  if (expected.length === supplied.length && timingSafeEqual(expected, supplied)) {
    const response = NextResponse.next();
    response.headers.set("Cache-Control", "private, no-store");
    return response;
  }

  return new NextResponse("Dashboard sign-in required.", {
    status: 401,
    headers: {
      "WWW-Authenticate": 'Basic realm="WorkflowIQ", charset="UTF-8"',
      "Cache-Control": "no-store",
    },
  });
}

export const config = {
  matcher: ["/((?!_next/static/|_next/image/|icon\\.svg$).*)"],
};
