# Spec 007 — Quiz reviews (spaced repetition) & progress stats

**Status:** done
**Branch:** feat/reviews

## Goal
Finish the Learning engine (PRODUCT.md §2.4): weak topics come back after 1, 3 and 7 days, and
the reader sees their progress: % read, streak, topics mastered.

## User story
As a reader, when I get a quiz question wrong I want it to come back later until I know it, and I
want to see that I'm making progress, so that I keep reading every day.

## Rules
- Only a question answered **wrong** becomes a review item ("weak topic"). Due in 1 day, step 0.
- Review right: step 0 → due in 3 days (step 1); step 1 → due in 7 days (step 2); step 2 →
  **mastered** (step 3, no due date). Review wrong: back to step 0, due in 1 day.
- Saving the same question again for the same book restarts it at step 0 (no duplicates).
- The server checks the answer; the due list never includes the right answer.
- A day counts toward the streak when the user saves reading progress, saves a review item or
  answers a review. Days are UTC dates. The streak counts consecutive days ending today, or
  ending yesterday if nothing happened yet today.

## Acceptance criteria (each one becomes a test)
- [x] `schedule(step, correct, now)` follows the rules above (`test_reviews.py`)
- [x] `streak(days, today)` (`test_reviews.py`)
- [x] `POST /books/{id}/review-items` `{question, options[4], answer_index, explanation, page?, chapter?}`
      → 201 `{id, next_review_at}`; 404 not your book; 409 not ready; page out of range → saved without page
- [x] `GET /reviews/due` → `{due_count, items:[{id, book_id, book_title, chapter, question, options, page, step}]}`,
      only the user's items, no answer
- [x] `POST /reviews/{id}/answer` `{choice}` → `{correct, answer_index, explanation, page, step, mastered, next_review_at}`;
      404 not yours; 409 not due yet / already mastered
- [x] `GET /stats` → `{books, avg_percent, streak_days, active_today, due, learning, mastered}`
- [x] Migration 0002: review columns on `quiz_items`, new `activity_days` table
- [x] Web: a wrong quiz answer is saved for review; home page shows stats and "Review N questions";
      `/review` asks due questions one at a time with explanation and a page link
      (`/books/{id}?page=N` opens that page)

## Out of scope
User time zones for the streak, email reminders for due reviews, per-topic grouping.
