# Spec 003 — Reading progress & bookmarks (backend)

**Status:** done (backend)
**Branch:** feat/ask-question

## Goal
The reader opens a book exactly where they stopped, on any device, and can bookmark pages
(PRODUCT.md §2.2.1 "Continue where I left off").

## User story
As a reader, I want the app to remember my page and let me bookmark pages, so that I can
pick up where I left off and jump back to important pages.

## Acceptance criteria (each one becomes a test)
- [x] All routes need login and only touch the user's own books (other user's book → 404)
- [x] `GET /books/{id}/progress` → `{last_page, percent, updated_at}`; never read yet → page 1, 0%
- [x] `PUT /books/{id}/progress` `{last_page, device?}` upserts the row; `last_page` must be
      `1..pages_count` (else 422); `percent` is computed by the server
- [x] Progress on a book that isn't `ready` → 409
- [x] `GET /reading` → the user's progress rows, most recent first (for the "Continue reading" card)
- [x] `GET /books/{id}/bookmarks` → bookmarks by page; `POST` `{page_no, label?}` (label ≤ 100
      chars, page in range) → 201; `DELETE /books/{id}/bookmarks/{bid}` → 204, someone else's → 404

## Edge cases
- Same page bookmarked twice → allowed (labels can differ)
- Saving progress very often (every few seconds) → one upsert per call, no history kept

## Security notes
- User id only from the token; every query filters by `user_id`.

## Out of scope
- Scroll position and audio position (fields exist; the UI sends them later)
- AI recap on return, voice commands

## Plan
1. `app/routes/reading.py` with the routes above, registered in `main.py`
2. `tests/test_reading_api.py` — fake DB, covers each criterion
