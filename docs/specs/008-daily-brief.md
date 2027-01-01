# Spec 008 — Daily Brief

**Status:** draft
**Branch:** feat/daily-brief

## Goal
PRODUCT.md §2.5: every day, each user gets 5–7 short news items on topics they picked (what
happened, why it matters to them, source link), by email at their chosen time and in the app.
They can vote 👍/👎 on items to improve ranking and ask a follow-up question about any item.

## User story
As a busy professional, I want a short daily brief on AI/LLM news and my own field, delivered at
a time I choose, so that I keep up without reading 50 sites.

## How it works
- **Sources:** a fixed list of public RSS/Atom feeds per built-in topic, kept in code
  (`app/feeds.py`). Users can't add feed URLs (no SSRF risk, no bad sources).
- **Collect** (hourly): fetch every feed, skip items already stored (`url_hash`) or older than
  48 h, then for each new item ask `MODEL_SMALL` (JSON) for a 2–3 sentence summary, the matching
  topics (built-in and custom topic names), and one "why it matters" line per matching topic.
  At most `BRIEF_MAX_NEW_ITEMS` (default 60) items are summarized per run, to cap OpenAI cost.
- **Send** (hourly): for each user whose brief is on, whose local time (`users.timezone`) has
  reached `users.brief_time`, and who has no sent digest for today's local date: pick up to 7
  items from the last 36 h that match their topics and weren't in an earlier digest, rank them,
  save the digest, email it, set `sent_at`. Fewer than 5 matching items → send what there is;
  zero → no digest and no email.
- **Ranking:** score = number of the user's topics the item matches + recency bonus (newer first)
  + the user's net votes on the item's source (👍 +1, 👎 −1, capped at ±3). One item per story:
  items with the same normalized title are treated as one.
- **Schedule:** `.github/workflows/brief.yml` runs hourly (GitHub Actions cron, free) and calls
  `POST /internal/brief/collect`, then `POST /internal/brief/send`. The same two steps run locally
  with `uv run python -m app.cli brief collect|send`.
- **Existing tables are enough** (migration 0001 already has `topics` with the 4 built-in topics,
  `user_topics`, `news_items`, `digests`, `news_feedback`, and `users.timezone`, `brief_time`,
  `brief_frequency`). `brief_frequency` = `daily` (on) or `off`. **No migration.**

## Acceptance criteria (each one becomes a test)
Parsing & collecting
- [ ] `parse_feed(xml)` reads RSS 2.0 and Atom into `{url, title, published_at, text}`; drops
      items without an http(s) link or title; strips HTML from text; bad XML → `[]`, no crash
- [ ] A feed response over 2 MB, a timeout, or a non-200 is skipped; the other feeds still run
- [ ] `collect` stores new items once (same URL twice → one row), skips items older than 48 h,
      summarizes at most `BRIEF_MAX_NEW_ITEMS`, and keeps only topic slugs that exist
- [ ] A malformed model reply for one item skips that item; the rest are saved

Sending
- [ ] `due_users(now)` returns users with brief on, whose local time ≥ `brief_time`, with no sent
      digest for their local date (tested across time zones and the UTC date boundary)
- [ ] `pick_items` returns ≤ 7 items matching the user's topics, none from an earlier digest, no
      two with the same normalized title, ordered by the ranking rule; 👎 on a source lowers it
- [ ] `send` saves the digest, emails it (mailer mocked), sets `sent_at`; running `send` twice in
      the same hour sends once
- [ ] A user without an email, or with zero matching items, is skipped and counted in the result
- [ ] An SMTP failure for one user leaves that digest unsent (retried next hour) and doesn't stop
      the others
- [ ] Email has plain-text and HTML parts; item text is HTML-escaped; links are only http(s);
      it has a link to the brief settings page

Internal routes
- [ ] `POST /internal/brief/collect` and `/send` need `Authorization: Bearer <INTERNAL_JOB_TOKEN>`
      (constant-time compare) → 401 wrong/missing token; 503 when the token isn't configured.
      They return counts only (`{fetched, new, summarized}` / `{sent, skipped, failed}`)

User routes (Clerk login)
- [ ] `GET /brief/settings` → `{enabled, brief_time, timezone, topics:[{id, name, custom, selected}]}`
      (built-in topics + the user's own custom topics only)
- [ ] `PUT /brief/settings` `{enabled, brief_time "HH:MM", timezone, topic_ids}` → 200; unknown or
      another user's topic id → 422; bad time zone (not in `zoneinfo`) → 422
- [ ] `POST /brief/topics` `{name}` (2–60 chars, trimmed) → 201 custom topic, selected; more than
      5 custom topics → 409; `DELETE /brief/topics/{id}` → 204 own custom topic, 404 otherwise
- [ ] `GET /brief/today` → the user's latest digest `{date, items:[{id, title, source, url,
      summary, why_it_matters, published_at, vote}]}`; `why_it_matters` is the line for one of
      the user's topics; no digest yet → `{date: null, items: []}`
- [ ] `POST /brief/items/{id}/vote` `{vote: 1 | -1 | 0}` → 200 (0 removes the vote); 404 if the
      item isn't in one of the user's digests
- [ ] `POST /brief/items/{id}/ask` `{question}` (1–1000 chars) → `{answer}` using only the item's
      title, source and summary as context; 404 if not in one of the user's digests

Web
- [ ] `/brief` page: today's items (title → source link, summary, why it matters, 👍/👎, "Ask
      about this" box with the answer below); empty state links to settings
- [ ] `/brief/settings`: topics (tick built-ins, add/remove custom), time, time zone (browser's
      zone as default), on/off switch
- [ ] Home page shows a "Today's brief (N items)" link

## Edge cases
- Feed down, slow, huge or malformed → skipped for this run; logged as the feed name only.
- Feed item without a date → treated as collected now.
- Same story from two feeds (different URLs, same title) → shown once.
- The user changes topics after today's digest → takes effect tomorrow.
- The user sets `brief_time` earlier than now after today's brief was sent → no second brief.
- DST changes → local time is computed with `zoneinfo` each run, so the hour follows the user.
- GitHub Actions cron can run late or skip an hour → "local time ≥ brief_time and not sent today"
  still sends on the next run.
- OpenAI down during collect → no items summarized; next run retries (items aren't stored until
  summarized).

## Security notes
- Internal routes: only the job token; never Clerk. The token lives in `.env` and in the GitHub
  repository's Actions secrets, never in code or logs.
- User routes: Clerk login; every read/write is filtered by `user_id`. Votes and questions only on
  items in the user's own digests. Custom topics are private to their owner (other users never see
  their names), even though news items are shared.
- Feed text is untrusted: it's passed to the model as quoted data with an instruction to ignore
  instructions inside it; model output is never executed; everything is HTML-escaped in the email
  and rendered as text in the web app; only http(s) links are kept.
- Feed URLs are fixed in code → no user-controlled fetching (no SSRF). Responses are size- and
  time-limited; XML parsed with the stdlib parser (expat in Python 3.12 blocks entity-expansion
  attacks); external entities aren't fetched.
- Logs never contain email addresses or question text; only counts and user ids.

## Out of scope
- Saving news items into the knowledge base (Phase 2, §2.6).
- Embedding-based clustering (`cluster_id`, `embedding_id` stay empty), learning-to-rank.
- User-added feed URLs; web search for custom topics (they only match items from the fixed feeds).
- Weekly frequency; one-click `List-Unsubscribe` header; email open/click tracking.
- Deploying the API to Vercel (separate task; needed before the GitHub workflow can reach it).

## Assumptions
1. No new library: feeds are fetched with `httpx` and parsed with stdlib `xml.etree`, rather than
   adding `feedparser`.
2. Summaries use `MODEL_SMALL` (new `.env` value needed if empty); "Ask about this" uses
   `MODEL_CHAT`.
3. `why_it_matters` is written per topic (shared by everyone with that topic), not per user — one
   model call per item instead of per item × user, which keeps OpenAI cost low.
4. Only the 4 built-in topics have their own feeds; custom topics are matched against items from
   all feeds.
5. New settings: `BRIEF_MAX_NEW_ITEMS` (default 60) and `WEB_BASE_URL` (for the settings link in
   the email), added to `config.py` and `.env.example`. `INTERNAL_JOB_TOKEN` already exists.
6. Items older than 30 days are deleted by `collect` (keeps Neon under the free tier); digests
   that point to deleted items just show fewer items.

## Answers (2027-01-01)
1. **API host:** Vercel. The GitHub workflow calls the Vercel URL once the API is deployed there
   (see deploy notes in PROGRESS: body-size and background-task limits still to check).
2. **Feeds:** open — starter list to be checked live and shown before committing.
3. **Model:** an OpenAI model set in `.env` as `MODEL_SMALL` (suggested `gpt-4.1-mini`, the
   same as `MODEL_CHAT`; the user picks the exact name).
4. **Send time:** open — default is the first hourly run at or after `brief_time`.

## Plan (written by the AI, approved by a human)
1. **Settings** — `app/config.py`, `.env.example` (`BRIEF_MAX_NEW_ITEMS`, `WEB_BASE_URL`) —
   `test_config.py`: defaults load.
2. **Feed list + parser** — `app/feeds.py` (feed list, `parse_feed`, `fetch_feed` with size/time
   limits) — `test_feeds.py`: RSS, Atom, missing link/title, HTML stripping, bad XML, oversize and
   timeout (httpx mocked).
3. **Collect** — `app/brief.py` (`collect`: dedupe, age filter, model summary with JSON
   validation, cap, 30-day cleanup) — `test_brief_collect.py`: dedupe, cap, bad model reply,
   unknown topic slugs dropped (model + DB mocked like existing tests).
4. **Pick + send** — `app/brief.py` (`due_users`, `pick_items`, `render_email`, `send`) —
   `test_brief_send.py`: time zones/UTC boundary, ranking + votes, no repeats, idempotent send,
   SMTP failure isolation, no-email user, HTML escaping.
5. **Internal routes + CLI** — `app/routes/internal.py`, `app/main.py`, `app/cli.py`
   (`brief collect|send`) — `test_internal_routes.py`: 401 / 503 / 200 with counts.
6. **User routes** — `app/routes/brief.py`, `app/main.py` — `test_brief_routes.py`: settings
   get/put + validation, custom topics (limit 5, private), today, vote (own digest only), ask
   (own digest only, model mocked).
7. **Web** — `apps/web/src/app/brief/page.tsx`, `apps/web/src/app/brief/settings/page.tsx`,
   home link in `apps/web/src/app/page.tsx`, API calls in `apps/web/src/lib/` — `tsc` +
   `next build` pass; checked in Chrome against the local API.
8. **Schedule** — `.github/workflows/brief.yml` (hourly cron + manual run; uses repository
   secrets `API_BASE_URL`, `INTERNAL_JOB_TOKEN`; disabled until the API is deployed) — workflow
   YAML reviewed; manual local run of `app.cli brief collect` then `send` against real Neon and
   SMTP, sending one brief to your own address.
9. **Record** — `docs/PROGRESS.md`, spec status → done; `make check` green.
