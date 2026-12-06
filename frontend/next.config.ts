import type { NextConfig } from "next";

const privateCacheHeaders = [
  { key: "Cache-Control", value: "private, no-store, no-cache, max-age=0, must-revalidate" },
  { key: "Pragma", value: "no-cache" },
  { key: "Expires", value: "0" },
];

const protectedPagePatterns = [
  "/dashboard/:path*",
  "/cases/:path*",
  "/departments/:path*",
  "/admin/:path*",
  "/legal/:path*",
  "/approvals/:path*",
  "/research/:path*",
  "/documents/:path*",
  "/users/:path*",
];

// Proxy browser API traffic through the Next.js origin. This avoids browser
// CORS preflights and keeps the HttpOnly refresh cookie first-party when the
// frontend (Vercel) and API (Render) are hosted on different sites.
const apiProxyTarget = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");

const nextConfig: NextConfig = {
  // Give each local dev port its own output directory. Multiple Next dev
  // servers sharing one directory can overwrite each other's manifests/chunks,
  // causing ChunkLoadError and a full-page reload loop. Keep production builds
  // isolated as well; UMURAGE_VERIFY_DIST_DIR remains available for one-off runs.
  distDir:
    process.env.UMURAGE_VERIFY_DIST_DIR ??
    (process.env.NODE_ENV === "development"
      ? `.next-dev-${process.env.UMURAGE_E2E_PORT ?? process.env.PORT ?? "3000"}`
      : ".next"),
  reactStrictMode: true,
  async headers() {
    return protectedPagePatterns.map((source) => ({
      source,
      headers: privateCacheHeaders,
    }));
  },
  async rewrites() {
    if (!apiProxyTarget) return [];
    return [
      {
        source: "/api/:path*",
        destination: `${apiProxyTarget}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
