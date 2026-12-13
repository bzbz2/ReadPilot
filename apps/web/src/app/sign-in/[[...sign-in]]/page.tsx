import { SignIn } from "@clerk/nextjs";
import { Suspense } from "react";

export default function SignInPage() {
  return (
    <main className="container auth-page">
      <Suspense>
        <SignIn />
      </Suspense>
    </main>
  );
}
