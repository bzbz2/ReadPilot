"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import ChatPanel from "@/components/ChatPanel";
import LearnPanel from "@/components/LearnPanel";
import { api, type Book, type Bookmark } from "@/lib/api";

const SAVE_DELAY_MS = 1500;

export default function Reader() {
  const { id } = useParams<{ id: string }>();
  const askedPage = Number(useSearchParams().get("page")); // e.g. a link from a review question
  const [book, setBook] = useState<Book | null>(null);
  const [page, setPage] = useState<number | null>(null);
  const [text, setText] = useState("");
  const [marks, setMarks] = useState<Bookmark[]>([]);
  const [error, setError] = useState("");
  const [chatOpen, setChatOpen] = useState(false);
  const [tab, setTab] = useState<"ask" | "learn">("ask");
  const textBox = useRef<HTMLDivElement>(null);

  // Load the book, where the reader stopped (or the page in the link), and their bookmarks.
  useEffect(() => {
    (async () => {
      try {
        const b = await api.getBook(id);
        setBook(b);
        if (b.status !== "ready") return;
        const [p, m] = await Promise.all([api.getProgress(id), api.listBookmarks(id)]);
        const start = Number.isInteger(askedPage) && askedPage >= 1 ? askedPage : p.last_page;
        setPage(Math.min(start, b.pages_count ?? 1));
        setMarks(m);
      } catch (e) {
        setError((e as Error).message);
      }
    })();
  }, [id]);

  // Show the page text whenever the page changes.
  useEffect(() => {
    if (page === null) return;
    let stale = false;
    api
      .getPage(id, page)
      .then((p) => !stale && setText(p.text || "(This page has no text.)"))
      .catch((e) => !stale && setText((e as Error).message));
    textBox.current?.scrollTo({ top: 0 });
    return () => {
      stale = true;
    };
  }, [id, page]);

  // Save the page a moment after the reader stops turning pages.
  useEffect(() => {
    if (page === null) return;
    const t = setTimeout(() => api.saveProgress(id, page).catch(() => {}), SAVE_DELAY_MS);
    return () => clearTimeout(t);
  }, [id, page]);

  const pages = book?.pages_count ?? 1;
  const goTo = useCallback(
    (n: number) => {
      if (Number.isFinite(n)) setPage(Math.min(Math.max(1, Math.round(n)), pages));
      setChatOpen(false);
    },
    [pages],
  );

  // Arrow keys turn pages (not while typing).
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement).tagName;
      if (tag === "TEXTAREA" || tag === "INPUT" || page === null) return;
      if (e.key === "ArrowRight") goTo(page + 1);
      if (e.key === "ArrowLeft") goTo(page - 1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [page, goTo]);

  async function toggleBookmark() {
    if (page === null) return;
    const here = marks.find((m) => m.page_no === page);
    try {
      if (here) {
        await api.deleteBookmark(id, here.id);
        setMarks((ms) => ms.filter((m) => m.id !== here.id));
      } else {
        const m = await api.addBookmark(id, page);
        setMarks((ms) => [...ms, m].sort((a, b) => a.page_no - b.page_no));
      }
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (error) {
    return (
      <main className="container">
        <p className="error">{error}</p>
        <Link href="/">← Back to my books</Link>
      </main>
    );
  }
  if (!book) return <main className="container muted">Loading…</main>;
  if (book.status !== "ready") {
    return (
      <main className="container">
        <h1>{book.title}</h1>
        <p className={book.status === "failed" ? "error" : "muted"}>
          {book.status === "failed" ? book.error : "This book is still being prepared. Try again in a minute."}
        </p>
        <Link href="/">← Back to my books</Link>
      </main>
    );
  }

  const marked = marks.some((m) => m.page_no === page);
  return (
    <main className="reader">
      <section className="pane card">
        <div className="pager">
          <Link href="/" className="muted" title="My books">
            ←
          </Link>
          <span className="title">{book.title}</span>
          <button onClick={() => goTo((page ?? 1) - 1)} disabled={page === 1} aria-label="Previous page">
            ◀
          </button>
          <span>
            <input
              type="number"
              min={1}
              max={pages}
              value={page ?? ""}
              onChange={(e) => goTo(Number(e.target.value))}
              aria-label="Page number"
            />{" "}
            / {pages}
          </span>
          <button onClick={() => goTo((page ?? 1) + 1)} disabled={page === pages} aria-label="Next page">
            ▶
          </button>
          <button onClick={toggleBookmark} title={marked ? "Remove bookmark" : "Bookmark this page"}>
            {marked ? "★ Bookmarked" : "☆ Bookmark"}
          </button>
        </div>
        <div className="bar" style={{ marginTop: 0, marginBottom: 8 }}>
          <div style={{ width: `${((page ?? 1) / pages) * 100}%` }} />
        </div>
        <div className="page-text" ref={textBox}>
          {text}
        </div>
        {marks.length > 0 && (
          <div className="marks">
            <span className="muted" style={{ fontSize: 13 }}>
              Bookmarks:
            </span>
            {marks.map((m) => (
              <button key={m.id} className="chip" onClick={() => goTo(m.page_no)}>
                p. {m.page_no}
                {m.label ? ` · ${m.label}` : ""}
              </button>
            ))}
          </div>
        )}
      </section>

      <section className={`pane card chat-pane${chatOpen ? " open" : ""}`}>
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === "ask"} onClick={() => setTab("ask")}>
            Ask
          </button>
          <button role="tab" aria-selected={tab === "learn"} onClick={() => setTab("learn")}>
            Learn
          </button>
        </div>
        {/* Both stay mounted so switching tabs keeps the chat and any quiz in progress. */}
        <div className="tab-body" hidden={tab !== "ask"}>
          {page !== null && <ChatPanel bookId={id} page={page} goTo={goTo} />}
        </div>
        <div className="tab-body" hidden={tab !== "learn"}>
          {page !== null && <LearnPanel bookId={id} page={page} pagesCount={pages} goTo={goTo} />}
        </div>
      </section>
      <button className="primary chat-toggle" onClick={() => setChatOpen((o) => !o)}>
        {chatOpen ? "Close" : "Ask tutor"}
      </button>
    </main>
  );
}
