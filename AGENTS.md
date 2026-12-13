# AGENTS.md

Rules for every AI coding agent working in this repo (Claude Code, Cursor, Codex, Copilot, Gemini…).
Keep this file short. Add a rule only when the AI makes the same mistake twice.

## Project
**What:** ReadPilot. Read any book with an AI tutor beside you, plus a daily AI brief by email.
**Stack:** All logic in Python 3.12 FastAPI (uv, SQLAlchemy Core, Alembic). Next.js PWA is only
the UI and calls the API. Services: Neon Postgres (data), OpenAI (AI), Pinecone (book search),
Cloudflare R2 (book files), Clerk (login), SMTP (email). Don't add other services without asking.
**Budget:** $0 except OpenAI. Free tiers only. Public PyPI/npm only.

## Where things are
- `apps/api/app/` — FastAPI app: `main.py` (routes), `config.py` (settings from repo-root `.env`),
  `db.py` (database layer), `cli.py` (migrations), `models/` (tables).
- `apps/api/alembic/versions/` — migrations, written by hand.
- `apps/api/tests/` — pytest tests.
- `apps/web/` — Next.js 16 PWA: `src/app/` (pages), `src/components/`, `src/lib/api.ts` (the only place that calls the API).
- `docs/PRODUCT.md` — the product plan: features and who it's for. Specs come from here.
- `docs/specs/` — one spec per feature. No spec = no code.
- `docs/decisions/` — ADRs: why we chose X.
- `docs/PROGRESS.md` — read at the start of every session, update at the end.

## Commands
- Install: `cd apps/api && uv sync --python 3.12`
- Run API: `cd apps/api && uv run uvicorn app.main:app --reload` (check `GET /healthz`)
- Run API without Clerk (local only): `DEV_USER_ID=dev_user uv run uvicorn app.main:app --reload`
- Migrate: `cd apps/api && uv run python -m app.cli migrate` (`--dry` to preview)
- **Check (must pass before saying "done"):** `make check` (ruff + pytest + gitleaks secret scan)

## Project rules
- Database: build queries with SQLAlchemy Core and run them through `app.db.Database`
  (`fetch_all` / `fetch_one` / `fetch_val` / `execute` / `transaction`). Rows are dicts.
- No interactive transactions (the Neon HTTPS driver can't do them). Writes that must be
  atomic go into one `transaction([...])` call.
- Migrations: write `upgrade()`/`downgrade()` by hand. `alembic --autogenerate` doesn't work here
  (it needs port 5432). No multi-statement plpgsql bodies (the CLI splits on `;\n`).
- OpenAI model names live only in `.env` (`MODEL_*`). Never hardcode a model name.
- New settings go in `app/config.py` AND `.env.example` (with fake values).
- Keep everything on a free tier. Ask before adding any paid service.

## How to work (every task)
1. **Explore** — read the spec, the related code, and `docs/PROGRESS.md`. Don't edit yet.
2. **Plan** — short numbered plan; each step says which test proves it. For multi-file work, wait for approval.
3. **Code** — the smallest change that meets the spec.
4. **Verify** — run `make check` and show the output. Fix until green.
5. **Record** — update `docs/PROGRESS.md`; commit with a clear message.

## Coding principles (adapted from the Karpathy guidelines)
- **Think before coding.** Say your assumptions. If the request can mean two things, ask.
- **Simplicity first.** Minimum code that solves the problem. No "might need later" features.
- **Surgical changes.** Touch only what the task needs. Don't reformat or refactor nearby code.
- **Goal = test.** "Fix the bug" means: write a failing test that shows it, then make it pass.

## Security (never break these)
- Never hardcode secrets. Use env vars; add new keys to `.env.example` with fake values.
- Never read, print, or commit `.env` or files in `secrets/`.
- Every API route checks login (Clerk JWT) AND that the user owns the data they touch.
- Validate all input. Never build SQL or shell commands by joining strings.
- Don't add a library without asking. Check it really exists, is maintained, and pin the version.
- Never log passwords, tokens, or personal data.
- Never disable a test, lint rule, or security check to make things pass.
- Only `NEXT_PUBLIC_*` vars reach the browser. Never put a secret in one.

## Git
- One feature = one branch. Small commits. Never commit straight to `main`.
- Never `git push --force` or rewrite shared history.

## When stuck
Failed twice at the same thing → stop, explain what you tried, and ask.
