"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Book, type RecentReading, type Stats } from "@/lib/api";

const STATUS_LABEL: Record<Book["status"], string> = {
  uploading: "Uploading…",
  processing: "Reading the book…",
  ready: "Ready",
  failed: "Failed",
};

export default function Library() {
  const [books, setBooks] = useState<Book[] | null>(null);
  const [recent, setRecent] = useState<RecentReading[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [over, setOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const [b, r, s] = await Promise.all([api.listBooks(), api.recentReading(), api.stats()]);
      setBooks(b);
      setRecent(r);
      setStats(s);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // While a book is being processed, check again every few seconds.
  const busy = books?.some((b) => b.status === "uploading" || b.status === "processing");
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [busy, load]);

  async function upload(file: File | undefined) {
    if (!file) return;
    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are supported for now.");
      return;
    }
    setUploading(true);
    setError("");
    try {
      await api.uploadBook(file);
      await load();
    } catch (e) {
      setError(`Upload failed: ${(e as Error).message}`);
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function remove(book: Book) {
    if (!window.confirm(`Delete "${book.title}"? This can't be undone.`)) return;
    try {
      await api.deleteBook(book.id);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const byId = new Map(books?.map((b) => [b.id, b]));
  const last = recent.find((r) => byId.get(r.book_id)?.status === "ready");
  const lastBook = last && byId.get(last.book_id);
  const progressOf = new Map(recent.map((r) => [r.book_id, r]));

  return (
    <main className="container">
      {stats && stats.books > 0 && (
        <section className="stats" aria-label="Your progress">
          <div className="stat">
            <strong>{stats.streak_days}</strong>
            <span>day streak{stats.streak_days > 0 && !stats.active_today ? " · read today to keep it" : ""}</span>
          </div>
          <div className="stat">
            <strong>{Math.round(stats.avg_percent)}%</strong>
            <span>read on average</span>
          </div>
          <div className="stat">
            <strong>{stats.mastered}</strong>
            <span>topics mastered{stats.learning ? ` · ${stats.learning} learning` : ""}</span>
          </div>
          <div className="stat review">
            {stats.due > 0 ? (
              <Link href="/review">
                <button className="primary">
                  Review {stats.due} question{stats.due === 1 ? "" : "s"}
                </button>
              </Link>
            ) : (
              <span className="muted">No reviews due</span>
            )}
          </div>
        </section>
      )}

      {lastBook && last && (
        <section className="card continue">
          <div style={{ flex: 1 }}>
            <h2>Continue reading</h2>
            <div className="title">{lastBook.title}</div>
            <div className="muted">
              Page {last.last_page} of {lastBook.pages_count} · {Math.round(last.percent)}%
            </div>
            <div className="bar">
              <div style={{ width: `${last.percent}%` }} />
            </div>
          </div>
          <Link href={`/books/${lastBook.id}`}>
            <button className="primary">Continue</button>
          </Link>
        </section>
      )}

      <div
        className={`drop${over ? " over" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          upload(e.dataTransfer.files[0]);
        }}
      >
        <p style={{ margin: "0 0 10px" }}>Drop a PDF here, or</p>
        <input
          ref={fileInput}
          type="file"
          accept="application/pdf"
          hidden
          onChange={(e) => upload(e.target.files?.[0])}
        />
        <button className="primary" disabled={uploading} onClick={() => fileInput.current?.click()}>
          {uploading ? "Uploading…" : "Upload a book"}
        </button>
        <p className="muted" style={{ margin: "10px 0 0", fontSize: 13 }}>
          PDF up to 50 MB. Usually ready in 1–2 minutes.
        </p>
      </div>

      {error && <p className="error">{error}</p>}

      <h1>My books</h1>
      {books === null && !error && <p className="muted">Loading…</p>}
      {books?.length === 0 && <p className="muted">No books yet. Upload your first one above.</p>}
      <div className="books">
        {books?.map((b) => {
          const p = progressOf.get(b.id);
          const body = (
            <>
              <div className="title">{b.title}</div>
              <div className={`status ${b.status}`} title={b.error ?? undefined}>
                {STATUS_LABEL[b.status]}
                {b.status === "ready" && b.pages_count ? ` · ${b.pages_count} pages` : ""}
              </div>
              {b.status === "failed" && b.error && <div className="error" style={{ fontSize: 13 }}>{b.error}</div>}
              {p && (
                <div className="bar">
                  <div style={{ width: `${p.percent}%` }} />
                </div>
              )}
            </>
          );
          return (
            <div key={b.id} className="card book">
              {b.status === "ready" ? <Link href={`/books/${b.id}`}>{body}</Link> : body}
              <div className="actions">
                {b.status === "ready" ? (
                  <Link href={`/books/${b.id}`} className="muted" style={{ fontSize: 13 }}>
                    {p ? `Page ${p.last_page}` : "Start reading"} →
                  </Link>
                ) : (
                  <span />
                )}
                <button className="link" onClick={() => remove(b)} aria-label={`Delete ${b.title}`}>
                  Delete
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </main>
  );
}
