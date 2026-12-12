---
description: Review current changes like a strict senior engineer.
---
Review `git diff main...HEAD` plus any uncommitted changes, against the spec in `docs/specs/` this branch implements.

Report with file:line for each finding:
1. Is every acceptance criterion met and tested?
2. Any changes nobody asked for (refactors, reformatting, extra features)?
3. Over-engineering: abstractions or config used only once?
4. Missing error handling or edge cases from the spec?
5. Anything that breaks the Security rules in AGENTS.md?

Group findings as must-fix / should-fix / nit. Don't change anything until I say so.
