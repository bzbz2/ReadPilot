# AI Book Tutor + Daily AI Brief — Final Product & Business Plan

**Working name ideas:** ReadPilot · PageMentor · TutorShelf (pick one, then check the domain)

**One-line pitch:** "Read any book with an AI tutor beside you. Ask about any page, by text or voice, and get a daily brief of what's new in your field."

---

## 0. Simple glossary (terms used in this plan)

| Term | Simple meaning |
|---|---|
| PWA | Progressive Web App: a website that installs on the phone like an app. One codebase works for web and mobile. |
| RAG | The book is cut into small pieces and stored; before answering, the AI searches for the right pieces. That's how it gives page numbers instead of guessing. |
| Embedding | A list of numbers that represents the meaning of a text piece, so you can search by meaning. |
| Namespace (Pinecone) | A separate "folder" inside one index. Each user gets their own, so users never see each other's books. |
| MRR | Monthly Recurring Revenue: the money from subscriptions each month. |
| Churn | The % of paying users who cancel each month. |
| MoR | Merchant of Record: a payment company (Paddle or Lemon Squeezy) that sells on your behalf and handles global sales tax. |
| Activation | The moment a new user gets real value (e.g., uploads a book and asks 3 questions). |

## 1. The problem

Busy professionals (like Breeze: lots of meetings, lots of reading) need to:

- Learn from books faster, and get unstuck when they hit a hard page.
- Keep up with AI / LLM news and their own field (e.g., ad measurement) without reading 50 sites.

Existing tools mostly let you chat about a PDF. None combine reading the book + asking on any page + voice tutor + tracking your learning + a daily personal brief in one app.

## 2. Product features

### 2.1 Book Upload
- Upload PDF / EPUB (web or phone)
- "Share to app" from email/Drive (PWA share target)
- Photo of a paper page → OCR (later phase)
- Processing status: Uploading → Reading → Ready (book usually ready in 1–2 minutes)

### 2.2 📖 Reading Mode (core feature)
- Left: the book reader (page by page). Right: the AI chat panel. On the phone, the chat is a bottom sheet.
- Select text → quick menu: Explain simply · Give example · Explain like a data scientist · Why does this matter?
- "I'm stuck on this page" button: the AI already knows the current page.
- Charts, tables, formulas: the page is sent as an image to a vision model.
- Ask across the book: "Where was this defined?" The answer has clickable page links.
- No-spoiler mode: only uses pages already read (toggle).
- Highlights + notes, and AI answers can be saved to the page.
- "Stuck points" list, auto-saved, which becomes review material.

#### 2.2.1 🔖 Bookmarks & "Continue where I left off"
- **Auto-resume:** the app saves the last page (and scroll position) automatically every few seconds and when the user closes the book. Next time, the book opens on that exact spot, on any device (phone ↔ laptop).
- **"Continue reading" card** on the home screen: book cover + "Page 87 of 320 · 27%" + Continue button.
- **Manual bookmarks:** tap the 🔖 icon to mark any page, with an optional label (e.g., "important formula", "re-read later").
- **Bookmarks list per book:** tap to jump straight to that page.
- **Voice:** "Bookmark this page" / "Take me to my last bookmark" / "Where did I stop?"
- **AI recap on return:** "Last time you were on page 87, learning about A/B test power. Want a 30-second recap before you continue?"
- **"Read to me"** mode also saves the exact sentence where audio stopped, so listening resumes from there.

### 2.3 🎙️ Voice Tutor (mobile first)
- One big mic button for a hands-free conversation
- Interrupt any time ("wait, what does that mean?")
- "Read to me" mode: the AI reads aloud → "stop, explain" → "continue"
- Short, spoken-style answers
- The same chat history as text

### 2.4 🧠 Learning Engine
- Chapter summaries (on request, not forced)
- 5-question quiz after each chapter
- Spaced repetition: weak topics come back after 1, 3 and 7 days
- Progress: % read, streak, topics mastered

### 2.5 📰 Daily Brief
- The user picks topics: AI/LLM news, new models, ad measurement / MMM / incrementality, data science methods, or adds custom ones
- 5–7 items per day, each with what happened + why it matters to you + source link
- Delivered by email at the user's chosen time, and also shown in-app
- 👍/👎 per item, which improves ranking
- "Ask about this" on any news item; it can also be saved into the user's knowledge base

### 2.6 🗂️ Personal Knowledge Base (Phase 2)
- Saved articles + books + notes in one place
- Ask questions across everything: "What do my books and saved articles say about incrementality testing?"
- Meeting prep: a quick brief on a topic from her own material
