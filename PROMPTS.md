# Copy-paste prompts

Replace the text in <angle brackets>. These work in any AI coding tool.

---

## 1. Start a new project
```
Read AGENTS.md. Ask me up to 5 questions about the project, then fill in the
"Project", "Where things are" and "Commands" sections. Set up ONE check command
that runs lint + tests + a secret scan. Don't build any features yet.
```

## 2. Plan a feature (no code)
```
I want to add: <feature>.
Don't write code yet. Create docs/specs/NNN-<name>.md from docs/specs/_TEMPLATE.md.
List your assumptions and questions. Give a numbered plan where every step names
the files it touches and the test that proves it. Then wait for my approval.
```

## 3. Build one step
```
Implement step <N> of docs/specs/<file>.md only.
Write the test first, then the code. Run the check command and show me the output.
Don't touch files outside this step.
```

## 4. Fix a bug
```
Bug: <what happens> — expected: <what should happen>.
First write a failing test that reproduces it. Then fix it with the smallest change.
Don't refactor anything else. Run the check command.
```

## 5. Compare options before adding a library
```
I need <capability>. Give me 2–3 options with pros/cons, size, and how actively
maintained each is. Confirm each package really exists. Don't install anything yet.
```

## 6. Review before merging
```
Review all changes on this branch against the spec. Report: missing tests,
changes nobody asked for, over-engineering, and security problems — with file:line.
Don't fix anything yet.
```

## 7. Security pass
```
Act as a strict security reviewer who didn't write this code. Check for: secrets in
code or logs, routes without login, users reaching other users' data, SQL/shell
built from strings, missing input validation, unsafe new packages. Give a table:
severity | file:line | problem | fix.
```

## 8. End of session
```
Add an entry to the top of docs/PROGRESS.md: what was done, does the check pass,
decisions made, the exact next step, and open questions. Under 15 lines.
```

## 9. When the AI is stuck
```
Stop. Summarize what you tried, why each attempt failed, and what you think the
real cause is. Don't try another fix until I reply.
```
