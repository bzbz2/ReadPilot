# PROGRESS — session log (newest on top)

AI: read this before starting. Before `/clear`, run `/handoff` to add an entry.

---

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
