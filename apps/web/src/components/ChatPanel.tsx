"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

type Msg = { role: "user" | "assistant" | "err"; text: string; citations?: number[] };

const QUICK = [
  { label: "I'm stuck on this page", q: "I'm stuck on this page. Explain it simply." },
  { label: "Explain simply", q: "Explain the main idea of this page in simple words." },
  { label: "Give an example", q: "Give me a concrete example of the idea on this page." },
  { label: "Why does this matter?", q: "Why does the idea on this page matter?" },
];

const CITE = /\[(?:p|pp|page)\.?\s*(\d+)(?:\s*[-–]\s*\d+)?\]/gi;

/** Turn "[p. 12]" in an answer into buttons that jump to that page. */
export function withCitations(text: string, goTo: (page: number) => void) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(CITE)) {
    const at = m.index ?? 0;
    parts.push(text.slice(last, at));
    const page = Number(m[1]);
    parts.push(
      <button key={at} className="cite" onClick={() => goTo(page)} title={`Go to page ${page}`}>
        {m[0].slice(1, -1)}
      </button>,
    );
    last = at + m[0].length;
  }
  parts.push(text.slice(last));
  return parts;
}

export default function ChatPanel({
  bookId,
  page,
  goTo,
}: {
  bookId: string;
  page: number;
  goTo: (page: number) => void;
}) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [question, setQuestion] = useState("");
  const [aboutPage, setAboutPage] = useState(true);
  const [busy, setBusy] = useState(false);
  const conversation = useRef<string | null>(null);
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  async function ask(text: string, withPage = aboutPage) {
    const q = text.trim();
    if (!q || busy) return;
    setQuestion("");
    setBusy(true);
    setMessages((m) => [...m, { role: "user", text: withPage ? `${q}  (p. ${page})` : q }]);
    try {
      const r = await api.ask(bookId, q, withPage ? page : undefined, conversation.current);
      conversation.current = r.conversation_id;
      setMessages((m) => [...m, { role: "assistant", text: r.answer, citations: r.citations }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "err", text: (e as Error).message }]);
    } finally {
      setBusy(false);
    }
  }

  function newChat() {
    conversation.current = null;
    setMessages([]);
  }

  return (
    <>
      <div className="pager">
        <h2 style={{ margin: 0, marginRight: "auto" }}>Ask the tutor</h2>
        {messages.length > 0 && (
          <button className="link" onClick={newChat}>
            New chat
          </button>
        )}
      </div>
      <div className="chat" ref={list} aria-live="polite">
        {messages.length === 0 && (
          <p className="muted">
            Ask anything about this book. Answers come from the book, with page links you can click.
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.role === "assistant" ? withCitations(m.text, goTo) : m.text}
          </div>
        ))}
        {busy && <div className="msg assistant muted">Thinking…</div>}
      </div>
      <div className="quick">
        {QUICK.map((x) => (
          <button key={x.label} className="chip" disabled={busy} onClick={() => ask(x.q, true)}>
            {x.label}
          </button>
        ))}
      </div>
      <div className="composer">
        <textarea
          rows={3}
          value={question}
          placeholder="Ask about this book… (Enter to send)"
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              ask(question);
            }
          }}
          maxLength={2000}
        />
        <div className="row">
          <label className="grow">
            <input type="checkbox" checked={aboutPage} onChange={(e) => setAboutPage(e.target.checked)} />{" "}
            About the page I&apos;m on (p. {page})
          </label>
          <button className="primary" disabled={busy || !question.trim()} onClick={() => ask(question)}>
            Ask
          </button>
        </div>
      </div>
    </>
  );
}
