import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";

// Every page needs a signed-in user except the sign-in and sign-up pages.
const isPublic = createRouteMatcher(["/sign-in(.*)", "/sign-up(.*)", "/manifest.webmanifest"]);

export default clerkMiddleware(
  async (auth, req) => {
    if (!isPublic(req)) await auth.protect();
  },
  { signInUrl: "/sign-in", signUpUrl: "/sign-up" },
);

export const config = {
  matcher: [
    // Skip Next.js internals and static files
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
    "/__clerk/(.*)",
  ],
};
