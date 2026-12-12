---
description: Save session state to docs/PROGRESS.md before /clear.
---
Append a new entry at the top of `docs/PROGRESS.md`:

- Date and branch
- What was done (files changed, tests added)
- Current state: does `make check` pass?
- Decisions made (if any are big, create an ADR in `docs/decisions/`)
- Exact next step, written so a fresh session can start from it
- Open questions

Keep it under 15 lines. Then tell me it's safe to `/clear`.
