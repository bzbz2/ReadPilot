/**
 * Typed client for the ReadPilot API. The web app holds no business logic: it only calls this.
 *
 * Login: `AuthBridge` gives `setTokenGetter` Clerk's getToken, so every call sends the session
 * token. Without a getter (tests, local API with DEV_USER_ID) no token is sent.
 */

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type BookStatus = "uploading" | "processing" | "ready" | "failed";

export interface Book {
  id: string;
  title: string;
  author: string | null;
  status: BookStatus;
  error: string | null;
  pages_count: number | null;
  created_at: string;
}

export interface Progress {
  last_page: number;
  percent: number;
  updated_at: string | null;
}

export interface RecentReading extends Progress {
  book_id: string;
}

export interface Bookmark {
  id: string;
  page_no: number;
  label: string | null;
  created_at: string;
}

export interface Answer {
  conversation_id: string;
  message_id: string;
  answer: string;
  citations: number[];
}

export interface Chapter {
  title: string;
  page_start: number;
  page_end: number;
}

export interface Summary {
  summary: string;
  citations: number[];
}

export interface QuizQuestion {
  question: string;
  options: string[];
  answer_index: number;
  explanation: string;
  page: number | null;
}

export interface DueItem {
  id: string;
  book_id: string;
  book_title: string;
  chapter: string | null;
  question: string;
  options: string[];
  page: number | null;
  step: number;
}

export interface ReviewResult {
  correct: boolean;
  answer_index: number;
  explanation: string;
  page: number | null;
  step: number;
  mastered: boolean;
  next_review_at: string | null;
}

export interface Stats {
  books: number;
  avg_percent: number;
  streak_days: number;
  active_today: boolean;
  due: number;
  learning: number;
  mastered: number;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

let getToken: () => Promise<string | null> = async () => null;

export function setTokenGetter(fn: () => Promise<string | null>): void {
  getToken = fn;
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = await getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  let resp: Response;
  try {
    resp = await fetch(API_URL + path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the server. Is the API running?");
  }
  if (resp.status === 204) return undefined as T;
  const body = await resp.json().catch(() => null);
  if (!resp.ok) {
    const detail = body?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d: { msg?: string }) => d.msg).join(", ")
          : resp.statusText;
    throw new ApiError(resp.status, message || "Something went wrong");
  }
  return body as T;
}

const json = (data: unknown) => JSON.stringify(data);

export const api = {
  listBooks: () => call<Book[]>("/books"),
  getBook: (id: string) => call<Book>(`/books/${id}`),
  uploadBook: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return call<Book>("/books", { method: "POST", body: form });
  },
  deleteBook: (id: string) => call<void>(`/books/${id}`, { method: "DELETE" }),
  getPage: (id: string, n: number) => call<{ page_no: number; text: string }>(`/books/${id}/pages/${n}`),

  recentReading: () => call<RecentReading[]>("/reading"),
  getProgress: (id: string) => call<Progress>(`/books/${id}/progress`),
  saveProgress: (id: string, last_page: number) =>
    call<Progress>(`/books/${id}/progress`, { method: "PUT", body: json({ last_page, device: "web" }) }),

  listBookmarks: (id: string) => call<Bookmark[]>(`/books/${id}/bookmarks`),
  addBookmark: (id: string, page_no: number, label?: string) =>
    call<Bookmark>(`/books/${id}/bookmarks`, { method: "POST", body: json({ page_no, label }) }),
  deleteBookmark: (id: string, bookmarkId: string) =>
    call<void>(`/books/${id}/bookmarks/${bookmarkId}`, { method: "DELETE" }),

  chapters: (id: string) => call<Chapter[]>(`/books/${id}/chapters`),
  summary: (id: string, page_start: number, page_end: number) =>
    call<Summary>(`/books/${id}/summary`, { method: "POST", body: json({ page_start, page_end }) }),
  quiz: (id: string, page_start: number, page_end: number, count = 5) =>
    call<{ questions: QuizQuestion[] }>(`/books/${id}/quiz`, {
      method: "POST",
      body: json({ page_start, page_end, count }),
    }),

  saveForReview: (id: string, q: QuizQuestion, chapter?: string | null) =>
    call<{ id: string; next_review_at: string }>(`/books/${id}/review-items`, {
      method: "POST",
      body: json({ ...q, chapter: chapter ?? undefined }),
    }),
  dueReviews: () => call<{ due_count: number; items: DueItem[] }>("/reviews/due"),
  answerReview: (itemId: string, choice: number) =>
    call<ReviewResult>(`/reviews/${itemId}/answer`, { method: "POST", body: json({ choice }) }),
  stats: () => call<Stats>("/stats"),

  ask: (id: string, question: string, page?: number, conversation_id?: string | null) =>
    call<Answer>(`/books/${id}/ask`, {
      method: "POST",
      body: json({ question, page, conversation_id: conversation_id ?? undefined }),
    }),
};
