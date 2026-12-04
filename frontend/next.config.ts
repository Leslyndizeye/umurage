import type { NextConfig } from "next";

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
};

export default nextConfig;
