import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Keep the dev-only badge off the reader's bottom bar (bookmarks).
  devIndicators: { position: "top-right" },
};

export default nextConfig;
