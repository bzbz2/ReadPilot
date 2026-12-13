import type { Metadata, Viewport } from "next";
import Link from "next/link";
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
        <header className="topbar">
          <Link href="/" className="brand">
            ReadPilot
          </Link>
          <span className="tagline">Your AI reading tutor</span>
        </header>
        {children}
      </body>
    </html>
  );
}
