import type { Metadata, Viewport } from "next";
import { ClerkProvider, Show, UserButton } from "@clerk/nextjs";
import Link from "next/link";
import { Suspense } from "react";
import AuthBridge from "@/components/AuthBridge";
import "./globals.css";

export const metadata: Metadata = {
  title: "ReadPilot",
  description: "Read any book with an AI tutor beside you.",
  applicationName: "ReadPilot",
};

export const viewport: Viewport = {
  themeColor: "#1f3a8a",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <ClerkProvider signInUrl="/sign-in" signUpUrl="/sign-up">
          <header className="topbar">
            <Link href="/" className="brand">
              ReadPilot
            </Link>
            <span className="tagline">Your AI reading tutor</span>
            <span className="account">
              <Suspense>
                <Show when="signed-in">
                  <UserButton />
                </Show>
              </Suspense>
            </span>
          </header>
          <AuthBridge>{children}</AuthBridge>
        </ClerkProvider>
      </body>
    </html>
  );
}
