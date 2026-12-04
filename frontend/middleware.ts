import { NextResponse, type NextRequest } from "next/server";

/** Keep authenticated page documents and RSC responses out of browser caches. */
export function middleware(_request: NextRequest) {
  const response = NextResponse.next();
  response.headers.set("Cache-Control", "private, no-store, no-cache, max-age=0, must-revalidate");
  response.headers.set("Pragma", "no-cache");
  response.headers.set("Expires", "0");
  return response;
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/cases/:path*",
    "/departments/:path*",
    "/admin/:path*",
    "/legal/:path*",
    "/approvals/:path*",
    "/research/:path*",
    "/documents/:path*",
    "/users/:path*",
  ],
};
