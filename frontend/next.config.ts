import type { NextConfig } from "next";

const rawBackend =
  process.env.BACKEND_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000";

const backendOrigin = rawBackend.startsWith("http")
  ? rawBackend.replace(/\/+$/, "")
  : `https://${rawBackend.replace(/\/+$/, "")}`;

const nextConfig: NextConfig = {
  devIndicators: false,
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    if (process.env.NEXT_PUBLIC_USE_PROXY === "true") {
      return [
        {
          source: "/api/:path*",
          destination: `${backendOrigin}/api/:path*`,
        },
      ];
    }
    return [];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
