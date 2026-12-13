"""Quiz reviews (spaced repetition) and progress stats. Scoped to the signed-in user (spec 007)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, func, insert, select, update
from sqlalchemy.dialects.postgresql import Insert
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app import reviews
from app.auth import CurrentUser
from app.db import Database, get_db
from app.models import ActivityDay, Book, QuizItem, ReadingProgress
from app.routes.books import _own_book

router = APIRouter(tags=["reviews"])
DB = Annotated[Database, Depends(get_db)]
STREAK_LOOKBACK_DAYS = 400


class ReviewItemIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    options: list[Annotated[str, Field(min_length=1, max_length=500)]] = Field(
        min_length=4, max_length=4
    )
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(default="", max_length=2000)
    page: int | None = Field(default=None, ge=1)
    chapter: str | None = Field(default=None, max_length=200)

    @field_validator("question")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question is empty")
        return v


class ReviewItemOut(BaseModel):
    id: uuid.UUID
    next_review_at: datetime | None


class DueItem(BaseModel):
    id: uuid.UUID
    book_id: uuid.UUID
    book_title: str
    chapter: str | None
    question: str
    options: list[str]
    page: int | None
    step: int


class DueOut(BaseModel):
    due_count: int
    items: list[DueItem]


class AnswerIn(BaseModel):
    choice: int = Field(ge=0, le=3)


class AnswerOut(BaseModel):
    correct: bool
    answer_index: int
    explanation: str
    page: int | None
    step: int
    mastered: bool
    next_review_at: datetime | None


class StatsOut(BaseModel):
    books: int
    avg_percent: float
    streak_days: int
    active_today: bool
    due: int
    learning: int
    mastered: int


def mark_active(user: str) -> Insert:
    """Statement that records today (UTC) as an active day for the streak."""
    return (
        pg_insert(ActivityDay)
        .values(user_id=user, day=datetime.now(UTC).date())
        .on_conflict_do_nothing(index_elements=["user_id", "day"])
    )


@router.post(
    "/books/{book_id}/review-items",
    status_code=status.HTTP_201_CREATED,
    response_model=ReviewItemOut,
)
async def save_review_item(
    book_id: uuid.UUID, body: ReviewItemIn, user: CurrentUser, db: DB
) -> dict:
    book = await _own_book(db, user, book_id)
    if book["status"] != "ready":
        raise HTTPException(status.HTTP_409_CONFLICT, "Book is not ready yet")
    page = body.page if body.page and body.page <= (book["pages_count"] or 0) else None
    step, due = reviews.schedule(0, False, datetime.now(UTC))
    values = {
        "chapter": body.chapter,
        "answer": body.options[body.answer_index],
        "options": body.options,
        "answer_index": body.answer_index,
        "explanation": body.explanation,
        "page": page,
        "step": step,
        "next_review_at": due,
    }
    existing = await db.fetch_one(
        select(QuizItem.id).where(
            QuizItem.user_id == user,
            QuizItem.book_id == book_id,
            QuizItem.question == body.question,
        )
    )
    if existing:  # same question again: start it over instead of a duplicate
        write = (
            update(QuizItem)
            .where(QuizItem.id == existing["id"], QuizItem.user_id == user)
            .values(**values)
            .returning(QuizItem.id, QuizItem.next_review_at)
        )
    else:
        write = (
            insert(QuizItem)
            .values(user_id=user, book_id=book_id, question=body.question, **values)
            .returning(QuizItem.id, QuizItem.next_review_at)
        )
    rows = await db.transaction([write, mark_active(user)])
    return rows[0][0]


@router.get("/reviews/due", response_model=DueOut)
async def due_reviews(
    user: CurrentUser, db: DB, limit: Annotated[int, Query(ge=1, le=50)] = 20
) -> dict:
    is_due = and_(QuizItem.user_id == user, QuizItem.next_review_at <= func.now())
    count_rows, items = await db.transaction(
        [
            select(func.count()).select_from(QuizItem).where(is_due),
            select(
                QuizItem.id,
                QuizItem.book_id,
                Book.title.label("book_title"),
                QuizItem.chapter,
                QuizItem.question,
                QuizItem.options,
                QuizItem.page,
                QuizItem.step,
            )
            .join(Book, Book.id == QuizItem.book_id)
            .where(is_due, Book.user_id == user, QuizItem.options.is_not(None))
            .order_by(QuizItem.next_review_at)
            .limit(limit),
        ]
    )
    return {"due_count": next(iter(count_rows[0].values())), "items": items}


@router.post("/reviews/{item_id}/answer", response_model=AnswerOut)
async def answer_review(item_id: uuid.UUID, body: AnswerIn, user: CurrentUser, db: DB) -> dict:
    item = await db.fetch_one(
        select(
            QuizItem.id,
            QuizItem.answer_index,
            QuizItem.explanation,
            QuizItem.page,
            QuizItem.step,
            QuizItem.next_review_at,
        ).where(QuizItem.id == item_id, QuizItem.user_id == user)
    )
    if item is None or item["answer_index"] is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review question not found")
    now = datetime.now(UTC)
    if item["next_review_at"] is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Already mastered")
    if item["next_review_at"] > now:
        raise HTTPException(status.HTTP_409_CONFLICT, "Not due yet")
    correct = body.choice == item["answer_index"]
    step, due = reviews.schedule(item["step"], correct, now)
    await db.transaction(
        [
            update(QuizItem)
            .where(QuizItem.id == item_id, QuizItem.user_id == user)
            .values(step=step, next_review_at=due, last_reviewed_at=now),
            mark_active(user),
        ]
    )
    return {
        "correct": correct,
        "answer_index": item["answer_index"],
        "explanation": item["explanation"] or "",
        "page": item["page"],
        "step": step,
        "mastered": step >= reviews.MASTERED,
        "next_review_at": due,
    }


@router.get("/stats", response_model=StatsOut)
async def stats(user: CurrentUser, db: DB) -> dict:
    today = datetime.now(UTC).date()
    since = today - timedelta(days=STREAK_LOOKBACK_DAYS)
    books, progress, items, days = await db.transaction(
        [
            select(func.count())
            .select_from(Book)
            .where(Book.user_id == user, Book.status == "ready"),
            select(func.coalesce(func.avg(ReadingProgress.percent), 0).label("avg")).where(
                ReadingProgress.user_id == user
            ),
            select(
                func.count().filter(QuizItem.next_review_at <= func.now()).label("due"),
                func.count().filter(QuizItem.step < reviews.MASTERED).label("learning"),
                func.count().filter(QuizItem.step >= reviews.MASTERED).label("mastered"),
            ).where(QuizItem.user_id == user, QuizItem.answer_index.is_not(None)),
            select(ActivityDay.day).where(ActivityDay.user_id == user, ActivityDay.day >= since),
        ]
    )
    active: list[date] = [r["day"] for r in days]
    return {
        "books": next(iter(books[0].values())),
        "avg_percent": round(float(progress[0]["avg"]), 1),
        "streak_days": reviews.streak(active, today),
        "active_today": today in active,
        "due": items[0]["due"],
        "learning": items[0]["learning"],
        "mastered": items[0]["mastered"],
    }
