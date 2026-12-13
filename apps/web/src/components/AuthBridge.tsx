"use client";

import { useAuth } from "@clerk/nextjs";
import { setTokenGetter } from "@/lib/api";

/**
 * Hands Clerk's session token to the API client. The getter is set during render, before any
 * child page runs its effects, and children wait until Clerk has loaded, so the first API call
 * already carries the token.
 */
export default function AuthBridge({ children }: { children: React.ReactNode }) {
  const { getToken, isLoaded } = useAuth();
  setTokenGetter(() => getToken());
  if (!isLoaded) return <main className="container muted">Loading…</main>;
  return <>{children}</>;
}
