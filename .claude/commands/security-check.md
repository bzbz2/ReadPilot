---
description: Security pass over the current branch before a PR.
---
Use the `security-reviewer` subagent on `git diff main...HEAD`.

Then run the project's check command and confirm the secret scan and dependency audit pass.

Report findings as critical / high / medium / low with file:line and a suggested fix. Don't change code until I approve.
