import type { MetadataRoute } from "next";

// Makes the site installable on a phone (PWA). Icons come later with the brand.
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "ReadPilot",
    short_name: "ReadPilot",
    description: "Read any book with an AI tutor beside you.",
    start_url: "/",
    display: "standalone",
    background_color: "#f7f6f3",
    theme_color: "#1f3a8a",
  };
}
