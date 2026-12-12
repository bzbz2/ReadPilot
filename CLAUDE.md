@AGENTS.md

## Claude Code only
- Use plan mode (Shift+Tab) before any change that touches more than one file.
- Commands: `/plan-feature`, `/review`, `/security-check`, `/handoff` (in `.claude/commands/`).
- Run the `security-reviewer` subagent before a PR that touches login, payments, or user data.
- When the chat gets long: `/handoff`, then `/clear`, then start again from `docs/PROGRESS.md`.
