# Spec 001 — Login + book upload & processing (backend)

**Status:** built (backend), waiting on keys for a full live run
**Branch:** feat/book-upload

## Goal
A signed-in user uploads a PDF and the API makes it searchable by page, so the AI tutor
can answer with page numbers (PRODUCT.md §2.1).

## User story
As a reader, I want to upload a book and see it go Uploading → Reading → Ready,
so that I can start asking questions about it.

## Acceptance criteria
- [x] Every `/books` route needs a valid Clerk token (`test_auth.py`, `test_requires_login`)
- [x] `POST /books` accepts a PDF up to 50 MB, stores it in R2 at `books/<user>/<book>.pdf`,
      creates the book with status `uploading` and returns 201 (`test_upload_pdf`)
- [x] Non-PDF files get 415 and nothing is stored (`test_rejects_non_pdf`)
- [x] Processing saves each page's text to `pages`, embeds overlapping chunks with OpenAI,
      upserts them to Pinecone (namespace = user id) and records them in `chunks`; status `ready`
- [x] Bad, locked or text-less PDFs end as `failed` with a message the user can read
- [x] `GET /books`, `GET /books/{id}`, `GET /books/{id}/pages/{n}` only return the user's own books;
      someone else's book is 404 (`test_book_lookup_is_scoped_to_user`, `test_other_users_book_is_404`)
- [x] `DELETE /books/{id}` removes the Pinecone vectors, the R2 file and the rows

## Edge cases
- Scanned PDF (no text) → `failed`: "No text found…" (OCR is a later phase)
- Password-protected PDF → `failed`: "This PDF is password-protected."
- NUL bytes in extracted text are stripped (Postgres rejects them)

## Security notes
- User id comes only from the verified token (`sub`); issuer, expiry and `azp` (allowed origins) are checked.
- All book queries filter by `user_id`. Pinecone namespace per user.

## Out of scope (later specs)
- EPUB, OCR, page images for the vision model, chapter/TOC detection
- Processing in a separate worker (it runs as a FastAPI background task for now)
- Usage limits per plan

## Setup needed
- Clerk: `CLERK_JWKS_URL`, `CLERK_ISSUER`
- R2: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`
- OpenAI: `OPENAI_API_KEY`, `MODEL_EMBED=text-embedding-3-small`
- Pinecone: index `readpilot` (created 2026-12-06: serverless aws/us-east-1, 1536 dims, cosine)
