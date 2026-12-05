import type { NextConfig } from "next";

const rawApiUrl = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1"
)
  .trim()
  .replace(/\/$/, "");

const isValidHttpUrl = /^https?:\/\//i.test(rawApiUrl);

const nextConfig: NextConfig = {
  async rewrites() {
    if (!isValidHttpUrl) {
      return [];
    }
    return [
      {
        source: "/api/proxy/:path*",
        destination: `${rawApiUrl}/:path*`,
      },
    ];
  },
};

export default nextConfig;
