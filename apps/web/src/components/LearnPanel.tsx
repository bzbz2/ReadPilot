"use client";

import { useEffect, useState } from "react";
import { withCitations } from "@/components/ChatPanel";
import { api, type Chapter, type QuizQuestion } from "@/lib/api";

const MAX_PAGES = 50; // same limit as the API
const CUSTOM = "custom";

type Saved = "" | "saving" | "saved" | "failed";
type Quiz = { questions: QuizQuestion[]; index: number; picked: number | null; score: number; saved: Saved };

export default function LearnPanel({
  bookId,
  page,
  pagesCount,
  goTo,
}: {
  bookId: string;
  page: number;
  pagesCount: number;
  goTo: (page: number) => void;
}) {
  const [chapters, setChapters] = useState<Chapter[] | null>(null);
  const [choice, setChoice] = useState<string>(CUSTOM);
  const [start, setStart] = useState(page);
  const [end, setEnd] = useState(Math.min(page + 9, pagesCount));
  const [busy, setBusy] = useState<"" | "summary" | "quiz">("");
  const [error, setError] = useState("");
  const [summary, setSummary] = useState("");
  const [quiz, setQuiz] = useState<Quiz | null>(null);

  // Load chapters once; start on the chapter the reader is in.
  useEffect(() => {
    api
      .chapters(bookId)
      .then((cs) => {
        setChapters(cs);
        const i = cs.findIndex((c) => c.page_start <= page && page <= c.page_end);
        if (i >= 0) pick(String(i), cs);
      })
      .catch(() => setChapters([]));
  }, [bookId]);

  function pick(value: string, cs = chapters ?? []) {
    setChoice(value);
    const c = cs[Number(value)];
    if (value !== CUSTOM && c) {
      setStart(c.page_start);
      setEnd(Math.min(c.page_end, c.page_start + MAX_PAGES - 1));
    }
  }

  const tooLong = end - start + 1 > MAX_PAGES;
  const invalid = start < 1 || end > pagesCount || end < start || tooLong;

  async function run(kind: "summary" | "quiz") {
    setBusy(kind);
    setError("");
    setSummary("");
    setQuiz(null);
    try {
      if (kind === "summary") setSummary((await api.summary(bookId, start, end)).summary);
      else setQuiz({ questions: (await api.quiz(bookId, start, end)).questions, index: 0, picked: null, score: 0, saved: "" });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  function answer(i: number) {
    if (!quiz || quiz.picked !== null) return;
    const question = quiz.questions[quiz.index];
    const right = i === question.answer_index;
    setQuiz({ ...quiz, picked: i, score: quiz.score + (right ? 1 : 0), saved: right ? "" : "saving" });
    if (right) return;
    // A missed question comes back for review after 1, 3 and 7 days.
    const at = quiz.index;
    const chapter = choice !== CUSTOM ? chapters?.[Number(choice)]?.title : null;
    api
      .saveForReview(bookId, question, chapter)
      .then(() => "saved" as const, () => "failed" as const)
      .then((saved) => setQuiz((cur) => (cur && cur.index === at ? { ...cur, saved } : cur)));
  }

  const q = quiz && quiz.index < quiz.questions.length ? quiz.questions[quiz.index] : null;

  return (
    <div className="learn">
      <div className="range">
        {chapters && chapters.length > 0 && (
          <select value={choice} onChange={(e) => pick(e.target.value)} aria-label="Chapter">
            {chapters.map((c, i) => (
              <option key={i} value={i}>
                {c.title} (p. {c.page_start}–{c.page_end})
              </option>
            ))}
            <option value={CUSTOM}>Choose pages…</option>
          </select>
        )}
        <div className="row">
          Pages
          <input
            type="number"
            min={1}
            max={pagesCount}
            value={start}
            onChange={(e) => {
              setChoice(CUSTOM);
              setStart(Number(e.target.value));
            }}
            aria-label="First page"
          />
          to
          <input
            type="number"
            min={1}
            max={pagesCount}
            value={end}
            onChange={(e) => {
              setChoice(CUSTOM);
              setEnd(Number(e.target.value));
            }}
            aria-label="Last page"
          />
        </div>
        {tooLong && <div className="error">At most {MAX_PAGES} pages at a time.</div>}
        <div className="row">
          <button disabled={!!busy || invalid} onClick={() => run("summary")}>
            {busy === "summary" ? "Summarizing…" : "Summarize"}
          </button>
          <button className="primary" disabled={!!busy || invalid} onClick={() => run("quiz")}>
            {busy === "quiz" ? "Writing quiz…" : "Quiz me"}
          </button>
        </div>
      </div>

      <div className="learn-body">
        {error && <p className="error">{error}</p>}
        {!summary && !quiz && !error && !busy && (
          <p className="muted">
            Pick a chapter or pages, then get a short summary or a 5-question quiz with page links.
          </p>
        )}

        {summary && <div className="msg assistant">{withCitations(summary, goTo)}</div>}

        {q && quiz && (
          <div>
            <div className="muted" style={{ fontSize: 13 }}>
              Question {quiz.index + 1} of {quiz.questions.length} · Score {quiz.score}
            </div>
            <p className="question">{q.question}</p>
            {q.options.map((o, i) => {
              const state =
                quiz.picked === null ? "" : i === q.answer_index ? " right" : i === quiz.picked ? " wrong" : "";
              return (
                <button key={i} className={`option${state}`} onClick={() => answer(i)} disabled={quiz.picked !== null}>
                  {o}
                </button>
              );
            })}
            {quiz.picked !== null && (
              <div className="explain">
                <strong>{quiz.picked === q.answer_index ? "Correct! " : "Not quite. "}</strong>
                {q.explanation}{" "}
                {q.page && (
                  <button className="cite" onClick={() => goTo(q.page!)}>
                    p. {q.page}
                  </button>
                )}
                {quiz.saved === "saved" && <div className="saved-note">Saved for review: it comes back tomorrow.</div>}
                {quiz.saved === "failed" && <div className="saved-note">Couldn't save this for review.</div>}
                <div className="row" style={{ marginTop: 8 }}>
                  <button
                    className="primary"
                    onClick={() => setQuiz({ ...quiz, index: quiz.index + 1, picked: null, saved: "" })}
                  >
                    {quiz.index + 1 < quiz.questions.length ? "Next question" : "See score"}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {quiz && !q && (
          <div className="score">
            <div className="big">
              {quiz.score} / {quiz.questions.length}
            </div>
            <p className="muted">
              {quiz.score === quiz.questions.length
                ? "Perfect! You've got this chapter."
                : "Re-read the pages linked in the questions you missed, then try a new quiz."}
            </p>
            <button className="primary" onClick={() => run("quiz")}>
              New quiz
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
