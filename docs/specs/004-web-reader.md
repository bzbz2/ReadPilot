# Spec 004 — Web app: library + reader with AI tutor (frontend)

**Status:** done (local, no Clerk yet)
**Branch:** feat/ask-question

## Goal
The first real UI: upload books, read them page by page, and ask the tutor beside the page
(PRODUCT.md §2.1, §2.2, §2.2.1). The web app only calls the API; no logic of its own.

## Acceptance criteria (checked by hand in Chrome on 2026-12-13)
- [x] Library: list books with status; polls while a book is uploading/processing
- [x] Upload by button or drag-and-drop (PDF only), errors shown in plain words
- [x] "Continue reading" card with page, % and progress bar; delete a book (with confirm)
- [x] Reader opens at the saved page; page turns by buttons, page box or arrow keys
- [x] Progress saves 1.5 s after the reader stops turning pages
- [x] One-click bookmark toggle; bookmark chips jump to their page
- [x] Tutor chat: follow-ups keep the conversation; "about the page I'm on" toggle;
      quick prompts (stuck / explain simply / example / why it matters)
- [x] `[p. N]` in answers become buttons that jump to the page
- [x] Phone layout: chat becomes a bottom sheet with an "Ask tutor" button (CSS only, not yet tried on a phone)
- [x] PWA manifest (installable); icons come with the brand

## Security notes
- Only `NEXT_PUBLIC_API_URL` reaches the browser. No secrets in the web app.
- `src/lib/api.ts` has `setTokenGetter`: when Clerk is added, every call sends the session token.

## Out of scope (next)
- Clerk sign-in pages and token wiring (waiting on Clerk keys)
- Bookmark labels editor, highlights/notes, selected-text quick menu
- Showing the PDF itself (page images); we show extracted text for now
- Frontend unit tests (no test library added yet — needs approval)
