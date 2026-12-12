# Spec 002 — Ask a question about a book (backend)

**Status:** done (backend, live-tested 2026-12-12)
**Branch:** feat/ask-question

## Goal
A signed-in user asks a question about one of their books and gets an answer grounded in
the book, with the page numbers it came from (PRODUCT.md §2.2: "Ask across the book",
"I'm stuck on this page").

## User story
As a reader, I want to ask about my book (optionally about the page I'm on) and get an
answer with page links, so that I can get unstuck and check the source.

## Acceptance criteria (each one becomes a test)
- [x] `POST /books/{id}/ask` needs login; another user's book → 404
- [x] Book not `ready` → 409 "Book is still processing" (or its failure message)
- [x] Question is 1–2000 chars after trimming; otherwise 422
- [x] Optional `page` (the page being read): must be within `1..pages_count`, else 422;
      that page's text is always added to the context
- [x] The question is embedded and Pinecone is queried in the user's namespace, filtered to
      this `book_id`, top 6 chunks
- [x] The answer comes from `MODEL_CHAT`; the model is told to answer only from the given
      text and to cite pages as `[p. N]`
- [x] `citations` = cited page numbers that were actually in the context (others dropped),
      sorted, unique
- [x] No `conversation_id` → a new conversation is created for this book; with one, it must
      belong to this user and this book, else 404. The last 6 messages are sent as history
- [x] The user message and the answer are saved together in one `transaction([...])`
- [x] OpenAI or Pinecone error → 502 "The tutor is unavailable, please try again", nothing saved
- [x] `GET /books/{id}/conversations/{conv_id}/messages` returns that conversation's messages
      in order, scoped to the user

## Edge cases
- Nothing relevant found → the model says the book doesn't seem to cover it (no citations)
- Model cites a page that wasn't in the context → dropped from `citations`
- Prompt injection inside the book text → book text is passed as quoted data, never as instructions

## Security notes
- User id only from the verified token. Book, conversation and messages are all filtered by `user_id`.
- Pinecone namespace = user id, plus a `book_id` filter.
- Questions and answers are not logged.

## Out of scope (later specs)
- Streaming answers, voice, page images for the vision model, selected-text quick actions
- Usage limits per plan, no-spoiler mode

## Plan (written by the AI, approved by a human)
1. `app/tutor.py`: `retrieve()` (embed + Pinecone query), `build_messages()`, `parse_citations()`,
   `answer()` (chat call) — `tests/test_tutor.py` unit tests for citation parsing and prompt building
2. `app/clients.py`: `chat()` helper using `MODEL_CHAT` — covered by tutor tests (mocked)
3. `app/routes/chat.py`: `POST /books/{id}/ask`, `GET .../conversations/{cid}/messages`;
   register in `main.py` — `tests/test_chat_api.py` (login, 404, 409, 422, saves, 502, scoping)
4. No migration needed: `conversations` and `messages` tables already exist
5. `make check` steps green; update `docs/PROGRESS.md`
