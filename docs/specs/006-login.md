# Spec 006 — Login with Clerk (+ SMTP email sender)

**Status:** done (email claim in the session token still to switch on in Clerk)
**Branches:** feat/email-smtp, feat/clerk-login

## Goal
Real accounts: every page and API call belongs to a signed-in Clerk user. Email goes through our
own SMTP server (no Resend), ready for the daily brief.

## Acceptance criteria
- [x] Signed-out visitors to any page are sent to our `/sign-in` page; `/sign-in` and `/sign-up`
      are public (`src/proxy.ts`, checked with curl: `/` → 307 `/sign-in`)
- [x] Every API call sends Clerk's session token (`AuthBridge` → `setTokenGetter`); the API accepts
      it (`GET /books` 200 in Chrome) and rejects calls without one (401)
- [x] The web app reads only `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY` from the
      repo-root `.env` (`next.config.ts`); no other root secret enters the web app
- [x] The user's email is saved, and kept current, when the token carries an `email` claim
      (`test_auth.py::test_email_saved_when_token_has_it`)
- [x] `app/mailer.py` sends mail over SMTP (STARTTLS on 587, TLS on 465), From = `BRIEF_FROM_EMAIL`;
      line breaks in recipient/subject are rejected (`test_mailer.py`)

## Settings
`.env`: `CLERK_ISSUER`, `CLERK_JWKS_URL`, `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`,
`SMTP_HOST/PORT/USER/PASSWORD`, `BRIEF_FROM_EMAIL` (`BRIEF_REPLY_TO` optional).
Clerk dashboard → Sessions → Customize session token: `{"email": "{{user.primary_email_address}}"}`.

## Out of scope
Webhooks (user deleted in Clerk → delete data), sending any email (comes with the daily brief).
