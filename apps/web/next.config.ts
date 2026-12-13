import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { parseEnv } from "node:util";
import type { NextConfig } from "next";

// Next only reads .env files inside apps/web. Copy just the Clerk keys from the repo-root .env,
// so the API's secrets (database, OpenAI...) never enter the web app. Values already set win.
const ROOT_ENV = resolve(process.cwd(), "../../.env");
const FROM_ROOT = ["NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", "CLERK_SECRET_KEY"];
if (existsSync(ROOT_ENV)) {
  const parsed = parseEnv(readFileSync(ROOT_ENV, "utf8"));
  for (const name of FROM_ROOT) {
    const value = parsed[name]?.trim();
    if (value && !process.env[name]) process.env[name] = value;
  }
}

// Don't send Clerk SDK telemetry from development.
process.env.NEXT_PUBLIC_CLERK_TELEMETRY_DISABLED ??= "1";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Keep the dev-only badge off the reader's bottom bar (bookmarks).
  devIndicators: { position: "top-right" },
};

export default nextConfig;
