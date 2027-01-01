# PROGRESS — session log (newest on top)

AI: read this before starting. Before `/clear`, run `/handoff` to add an entry.

---

## 2027-01-01 · feat/book-upload → feat/daily-brief
- **Done:** R2 keys added by user; live round trip (put/get/delete) on `readpilot-dev` OK.
  Fast-forwarded `feat/book-upload` to `feat/reviews` (specs 002–007) and pushed it. Security
  review of `main...feat/book-upload`: no critical/high; medium follow-ups: DEV_USER_ID fallback
  when only one Clerk setting is set (`auth.py:75`), no per-user OpenAI/upload caps, PDF-bomb
  limits in `ingest.py`, JWKS refetch on unknown `kid` not rate-limited. Drafted spec 008
  (daily brief) on `feat/daily-brief`.
- **State:** `make check` passes (140 tests). PR for `feat/book-upload` not opened yet (`gh`
  not installed). Spec 008 is a draft waiting for approval.
- **Decisions:** Daily brief uses fixed RSS feeds (no paid news API) and an hourly GitHub Actions
  job calling internal routes protected by `INTERNAL_JOB_TOKEN`.
- **Next step:** user opens the PR and answers the spec 008 questions; then build spec 008.
- **Open questions:** where the API will be deployed (needed by the GitHub workflow).

## 2026-12-13 · feat/reviews
- **Done:** Spec 007 (quiz reviews + progress stats). Migration 0002 (applied to Neon): review
  columns on `quiz_items`, new `activity_days`. `app/reviews.py` (1/3/7-day schedule, streak),
  `app/routes/reviews.py` (`POST /books/{id}/review-items`, `GET /reviews/due`,
  `POST /reviews/{id}/answer`, `GET /stats`); saving progress counts toward the streak.
  Web: missed quiz questions are saved for review, stats row + "Review N questions" on the home
  page, `/review` page, reader opens `?page=N`. Fix: a quiz with one malformed question (live:
  5 options) no longer fails whole; bad questions are skipped.
- **State:** API: ruff + 140 tests + gitleaks pass. Web: `tsc` + `next build` pass. Live (Neon):
  save → no duplicate → early answer 409 → due → right → next in 3 days; streak 1. Chrome (API run
  as `live_test_user` with Clerk vars blanked): stats row, review wrong answer → "tomorrow",
  p.4 link opens page 4, quiz wrong answer → "Saved for review". Test review data removed.
- **Decisions:** streak days are UTC. Only wrong answers become review items. `MODEL_CHAT` in
  `.env` is now `gpt-4.1-mini`. Web runs on port 3002 (`next start`) because an old dev server
  still holds port 3000.
- **Next step:** user: email claim in Clerk session token, R2 keys. Then the daily brief (§2.5).
- **Open questions:** none.

## 2026-12-13 · feat/email-smtp + feat/clerk-login
- **Done:** Spec 006. `app/mailer.py` (SMTP via stdlib smtplib, no Resend; 5 tests). Clerk login in
  the web app: `@clerk/nextjs` 7.15.0 (approved), `src/proxy.ts` (all pages need login except
  /sign-in, /sign-up), sign-in/up pages, `UserButton` in the top bar, `AuthBridge` sends the token
  to the API. `next.config.ts` copies only the two Clerk keys from the root `.env`. API keeps the
  user's email current when the token has an `email` claim (1 test).
- **State:** API: ruff + 111 tests + gitleaks pass. Web: `tsc` + `next build` pass. Live: SMTP
  connect + login OK (nothing sent); in Chrome, signed in with Clerk, `/` → library, API `GET /books`
  200 with the Clerk token, 401 without. Clerk instance: brave-rhino-682 (development).
- **Decisions:** Clerk telemetry off. Old `live_test_user` test data is no longer reachable from the
  app (it belongs to the dev user).
- **Next step:** user: add the `email` claim in Clerk (Sessions → Customize session token), R2 keys.
  Then spaced repetition or the daily brief (uses `mailer.send_email`).
- **Open questions:** none.

## 2026-12-13 · feat/learning
- **Done:** Spec 005 (chapter summaries & quizzes). API: chapters from the PDF outline saved to
  `books.toc` (`ingest.extract_toc`), `app/learning.py`, `app/routes/learning.py`
  (`GET /chapters`, `POST /summary`, `POST /quiz`), `clients.chat(json=True)`. 25 new tests.
  Web: "Ask | Learn" tabs in the reader, `src/components/LearnPanel.tsx` (chapter/page picker,
  summary with page links, one-question-at-a-time quiz with explanations and final score).
- **State:** API: ruff + 105 tests + gitleaks pass. Web: `tsc` + `next build` pass. Live: a 6-page
  PDF with a 2-chapter outline → chapters 1–3 / 4–6; summary cites p.1–3; quiz on p.4–6 checked in
  Chrome (wrong answer shown red/green, page link jumps, tabs keep the quiz, score 4/5).
  Test books b002 + b005 (`live_test_user`) are still in Neon/Pinecone.
- **Decisions:** books processed before this have no chapters (`toc` empty) → the Learn tab shows
  a page-range picker; reprocess to get chapters. Quiz results are not saved yet.
  `uvicorn --reload` hung once on Windows; restart the API if new routes return 404.
- **Next step:** user: `MODEL_CHAT` + R2 keys in `.env`, Clerk sign-in. Then spaced repetition
  (save quiz results, review after 1/3/7 days; needs a migration) or the daily brief (§2.5).
- **Open questions:** none new.

## 2026-12-13 · feat/ask-question
- **Done:** Exact page citations (`[p.N]` markers in chunks, `app/ingest.py`). Spec 003: reading
  progress + bookmarks (`app/routes/reading.py`, 15 tests). Spec 004: the web app (`apps/web`,
  Next.js 16.5.1 + React 19.3.1 + TypeScript 5.9.3, plain CSS, no other libraries): library,
  upload, reader, tutor chat with clickable page citations, auto-saved progress, bookmarks, PWA manifest.
- **State:** API: ruff + 80 tests + gitleaks pass. Web: `tsc` + `next build` pass. Clicked through
  the whole flow in Chrome against real Neon/OpenAI/Pinecone (API run with `DEV_USER_ID`).
  Test book `00000000-0000-4000-8000-00000000b002` (user `live_test_user`) is still in Neon/Pinecone;
  remove with the scratch `live_ingest.py cleanup` or `DELETE /books/{id}`.
- **Decisions:** bookmark is one click (no label prompt); Next dev badge moved top-right.
  The hydration warning in dev comes from a Chrome extension (`bis_skin_checked`), not our code.
  `next dev` writes `apps/web/AGENTS.md` itself; it is committed.
- **Next step:** user sets `MODEL_CHAT` and R2 keys in `.env`, then a real upload from the UI.
  Then Clerk (sign-in pages + `setTokenGetter`), then spec 005 (quizzes / chapter summaries) or the daily brief.
- **Open questions:** add a frontend test library (Vitest/Playwright)? Needs approval.

## 2026-12-12 · feat/ask-question
- **Done:** Spec 002 (ask a question): `app/tutor.py` (search + prompt + citation check),
  `clients.chat()`, `app/routes/chat.py` (`POST /books/{id}/ask`,
  `GET /books/{id}/conversations/{cid}/messages`). 26 new tests. No migration needed.
- **State:** ruff + pytest (65 tests) + gitleaks all pass. New OpenAI key works. Live test
  through the real API (Neon + OpenAI + Pinecone, `DEV_USER_ID`): ingest → ready; answers cite
  the right pages; follow-ups use history; current page is used; off-topic → no citations.
  Test data removed. `make` isn't installed on this Windows machine: ran the 3 check steps by hand.
- **Decisions:** live test used `MODEL_CHAT=gpt-5.4-mini` as a one-off env var; `.env` was not touched.
- **Next step:** user sets `MODEL_CHAT` (and `MODEL_SMALL`) in `.env`; add R2 keys so uploads
  work end to end; Clerk keys (`CLERK_JWKS_URL`, `CLERK_ISSUER`) postponed by user. Then start
  `apps/web` (Node 24 is now installed).
- **Open questions:** chunk text has no page markers, so a chunk covering pages 1–3 can only be
  cited as "pp. 1-3". Add page markers in `ingest.py` for exact page citations?

## 2026-12-12 · feat/book-upload
- **Done:** Local dev mode without Clerk: `DEV_USER_ID` (in `app/config.py`, used in `app/auth.py`).
  Only works while Clerk isn't configured. 3 new tests.
- **State:** `make check` passes (39 tests). `GET /books` as `dev_user` → 200 against real Neon.
- **Decisions:** Clerk postponed; the web app's Clerk setup waits until Node.js is installed.
- **Next step:** new OpenAI key + R2 keys, then rerun the live upload test; then spec 002 (ask a question).
- **Open questions:** none new.

## 2026-12-06 · feat/book-upload
- **Done:** Clerk login check (`app/auth.py`), service clients (`app/clients.py`), PDF processing
  (`app/ingest.py`), `/books` routes (`app/routes/books.py`), 15 new tests. Spec: `docs/specs/001-book-upload.md`.
  Created Pinecone index `readpilot`. Email will use SMTP instead of Resend (`app/config.py`).
- **State:** `make check` passes (36 tests). Live test: PDF → Neon pages works; stopped at OpenAI
  (API key expired). Book correctly ended as `failed`. Test data cleaned up.
- **Decisions:** keep Pinecone, R2, Clerk; SMTP instead of Resend. Processing runs as a FastAPI
  background task for now.
- **Next step:** user adds a new OpenAI key, Clerk and R2 keys, and the SMTP lines in `.env.example`.
  Rerun the live test, then spec 002: ask a question about a book (answers with page numbers).
- **Open questions:** business part of the plan still missing.

## 2026-12-06 · main
- **Done:** Cloned repo. Installed API deps (`uv sync`). Added the vibe-coding-kit files
  (AGENTS.md, CLAUDE.md, PROMPTS.md, `.claude/`, `docs/`) and a `Makefile` with `make check`.
- **State:** ruff clean, 21 tests pass. Secret scan needs `brew install gitleaks`.
  No `.env` yet, so the API can't start and the migration hasn't been applied.
- **Decisions:** none yet.
- **Next step:** create `.env` with `DATABASE_URL` (Neon), run
  `uv run python -m app.cli migrate`, then check `GET /healthz`.
- **Open questions:** product plan saved to `docs/PRODUCT.md` (sections 0–2: features). The
  business part (pricing, MoR, phases) and the phase-1 build plan
  (`~/.wibey/plans/readpilot_phase1.plan.md`) are still missing.
