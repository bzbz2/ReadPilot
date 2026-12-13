"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type DueItem, type ReviewResult } from "@/lib/api";

const NEXT_STEP: Record<number, string> = { 1: "in 3 days", 2: "in 7 days" };

function whenNext(r: ReviewResult): string {
  if (r.mastered) return "Mastered: you won't see this one again.";
  if (!r.correct) return "It comes back tomorrow.";
  return `It comes back ${NEXT_STEP[r.step] ?? "later"}.`;
}

export default function Review() {
  const [items, setItems] = useState<DueItem[] | null>(null);
  const [index, setIndex] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [result, setResult] = useState<ReviewResult | null>(null);
  const [right, setRight] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .dueReviews()
      .then((d) => setItems(d.items))
      .catch((e) => setError((e as Error).message));
  }, []);

  async function answer(choice: number) {
    if (!items || picked !== null) return;
    setPicked(choice);
    setError("");
    try {
      const r = await api.answerReview(items[index].id, choice);
      setResult(r);
      if (r.correct) setRight((n) => n + 1);
    } catch (e) {
      setPicked(null);
      setError((e as Error).message);
    }
  }

  function next() {
    setIndex((i) => i + 1);
    setPicked(null);
    setResult(null);
  }

  const item = items && index < items.length ? items[index] : null;

  return (
    <main className="container">
      <div className="review-card">
        <h1>Review</h1>
        {error && <p className="error">{error}</p>}
        {items === null && !error && <p className="muted">Loading…</p>}

        {items?.length === 0 && (
          <div className="card">
            <p>Nothing to review right now. Questions you miss in a quiz come back here after 1, 3 and 7 days.</p>
            <Link href="/">← Back to my books</Link>
          </div>
        )}

        {item && (
          <div className="card">
            <div className="meta">
              Question {index + 1} of {items!.length} · {item.book_title}
              {item.chapter ? ` · ${item.chapter}` : ""}
            </div>
            <p className="question">{item.question}</p>
            {item.options.map((o, i) => {
              const state = !result
                ? ""
                : i === result.answer_index
                  ? " right"
                  : i === picked
                    ? " wrong"
                    : "";
              return (
                <button key={i} className={`option${state}`} onClick={() => answer(i)} disabled={picked !== null}>
                  {o}
                </button>
              );
            })}
            {result && (
              <div className="explain">
                <strong>{result.correct ? "Correct! " : "Not quite. "}</strong>
                {result.explanation}{" "}
                {result.page && (
                  <Link className="cite" href={`/books/${item.book_id}?page=${result.page}`}>
                    p. {result.page}
                  </Link>
                )}
                <div className="saved-note">{whenNext(result)}</div>
                <div className="row" style={{ marginTop: 8 }}>
                  <button className="primary" onClick={next}>
                    {index + 1 < items!.length ? "Next question" : "Finish"}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {items && items.length > 0 && !item && (
          <div className="card score">
            <div className="big">
              {right} / {items.length}
            </div>
            <p className="muted">Review done. Come back tomorrow for the next ones.</p>
            <Link href="/">
              <button className="primary">Back to my books</button>
            </Link>
          </div>
        )}
      </div>
    </main>
  );
}
