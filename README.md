# ReadPilot

Read any book with an AI tutor beside you, plus a daily AI brief.

Monorepo:
- `apps/api` — FastAPI backend (Python 3.12, uv, SQLAlchemy async, Alembic)
- `apps/web` — Next.js 16 PWA (UI only; all logic stays in the API)

Plan: `~/.wibey/plans/readpilot_phase1.plan.md`

## Working with AI coding agents

Based on [vibe-coding-kit](https://github.com/arzzahid66/vibe-coding-kit):
- `AGENTS.md`: project rules for any AI agent (`CLAUDE.md` imports it for Claude Code).
- `docs/PROGRESS.md`: session log. Read it first, update it last.
- `docs/specs/`: one spec per feature, written before the code (`/plan-feature <idea>`).
- `docs/decisions/`: why we chose X. `docs/SECURITY-CHECKLIST.md`: run before each release.
- `.claude/`: slash commands (`/plan-feature`, `/review`, `/security-check`, `/handoff`),
  a `security-reviewer` subagent, and guardrails (no reading `.env`, no force-push, no `rm -rf`).
- `PROMPTS.md`: copy-paste prompts for other AI tools.
- `make check` = lint + tests + secret scan. Must pass before any change is "done".

## Cost

$0 except OpenAI: Neon Free, Pinecone Starter, Cloudflare R2 free tier, Clerk Free,
SMTP email, Vercel Hobby, Render Free, GitHub Actions (scheduler + CI). Public PyPI/npm only.

## Setup

Requires: Python 3.12 via [uv](https://docs.astral.sh/uv/), Node 20+.

1. Copy `.env.example` → `.env` at the repo root and fill values. Never commit `.env`.
2. Install API deps (public PyPI only):
   ```bash
   cd apps/api
   uv sync --python 3.12
   ```
   Web deps use the public npm registry (`apps/web/.npmrc`).
3. Tests / lint: `uv run pytest`, `uv run ruff check .`

## Database (Neon)

The Walmart network blocks Postgres port 5432, so by default (`DB_DRIVER=neon_http`)
the API talks to Neon over its HTTPS SQL endpoint (port 443, via the corporate proxy).
Set `DB_DRIVER=asyncpg` on hosts with direct 5432 access (e.g. Render) for lower latency.

Code builds queries with SQLAlchemy Core and runs them via `app.db.Database`
(`fetch_all` / `fetch_one` / `fetch_val` / `execute` / `transaction`). Rows are dicts.
No interactive transactions: group writes that must be atomic into one `transaction([...])`.

Migrations (`apps/api/alembic/versions`) — applied over HTTPS as one atomic batch:
```bash
cd apps/api
uv run alembic revision -m "describe change"   # write upgrade()/downgrade() by hand
uv run python -m app.cli migrate --dry          # preview SQL
uv run python -m app.cli migrate                # apply
uv run python -m app.cli current                # show revision
```
`alembic revision --autogenerate` needs a 5432 connection, so write migrations by hand.
`sql/0001_initial.sql` is a SQL copy of the first migration you can paste into the Neon SQL Editor.

## Run API

```bash
cd apps/api && uv run uvicorn app.main:app --reload
# GET http://localhost:8000/healthz -> {"status":"ok","db":"neon_http"}
```

## Run web app

```bash
cd apps/web && npm install && npm run dev     # http://localhost:3000
```
The app calls the API at `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
Login is Clerk: the web app reads `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY`
from the repo-root `.env`; the API needs `CLERK_ISSUER` and `CLERK_JWKS_URL`. The API accepts
tokens only from sites in `WEB_ORIGINS` (default `http://localhost:3000`).
Without Clerk settings the API can run as one local user instead (`DEV_USER_ID=dev_user`).
Checks: `npm run typecheck` and `npm run build`.
