# Spec 005 — Chapter summaries & quizzes

**Status:** done
**Branch:** feat/learning

## Goal
Help the reader check they understood a chapter: a short summary on request and a 5-question
quiz with explanations and page links (PRODUCT.md §2.4).

## User story
As a reader, after a chapter I want a quick summary and a short quiz, so that I know what
stuck and where to re-read.

## Acceptance criteria (each one becomes a test)
- [x] Processing saves the PDF's top-level chapters (its outline) to `books.toc` as
      `[{title, page}]`; a PDF without an outline gets `[]`; a broken outline never fails the book
- [x] `GET /books/{id}/chapters` → `[{title, page_start, page_end}]` (each chapter ends where the next starts)
- [x] `POST /books/{id}/summary` `{page_start, page_end}` → `{summary, citations}`
- [x] `POST /books/{id}/quiz` `{page_start, page_end, count=5}` (count 1–10) →
      `{questions: [{question, options[4], answer_index, explanation, page}]}`
- [x] Range rules for both: `1 ≤ start ≤ end ≤ pages_count` and at most 50 pages, else 422;
      book not ready → 409; another user's book → 404
- [x] Text sent to the model comes from the `pages` table for that range, with `[p.N]` markers,
      capped at 60,000 characters; book text is quoted data, never instructions
- [x] Quiz uses JSON output and is validated; bad JSON or wrong shape → 502; a question whose
      page is outside the range gets `page = null`
- [x] Summary citations keep only pages inside the range
- [x] Web: a "Learn" tab next to the chat: pick a chapter (or a page range), "Summarize",
      "Quiz me" (one question at a time, shows right answer + explanation + page link, final score)

## Edge cases
- Range has no text (blank pages) → 422 "These pages have no text"
- Model or network error → 502, nothing saved

## Security notes
- Same ownership checks as the other book routes; user id only from the token.

## Out of scope (later)
- Saving quiz results and spaced repetition (1/3/7 days) — needs a `quiz_items` interval column
- Chapters for PDFs without an outline (detect headings)
- Usage limits per plan
