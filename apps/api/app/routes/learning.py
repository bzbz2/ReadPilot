"""Chapters, summaries and quizzes for a book. Scoped to the signed-in user."""

import logging
import uuid
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from app import clients, learning, tutor
from app.auth import CurrentUser
from app.db import Database, get_db
from app.models import Book, Page
from app.routes.books import _own_book

log = logging.getLogger(__name__)
router = APIRouter(prefix="/books/{book_id}", tags=["learning"])
DB = Annotated[Database, Depends(get_db)]
UNAVAILABLE = "The tutor is unavailable, please try again"


class RangeIn(BaseModel):
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.page_end < self.page_start:
            raise ValueError("page_end must be at least page_start")
        if self.page_end - self.page_start + 1 > learning.MAX_RANGE_PAGES:
            raise ValueError(f"At most {learning.MAX_RANGE_PAGES} pages at a time")
        return self


class QuizIn(RangeIn):
    count: int = Field(default=5, ge=1, le=10)


class ChapterOut(BaseModel):
    title: str
    page_start: int
    page_end: int


class SummaryOut(BaseModel):
    summary: str
    citations: list[int]


class QuestionOut(BaseModel):
    question: str
    options: list[str]
    answer_index: int
    explanation: str
    page: int | None


class QuizOut(BaseModel):
    questions: list[QuestionOut]


async def _range_text(db: Database, user: str, book_id: uuid.UUID, body: RangeIn) -> str:
    book = await _own_book(db, user, book_id)
    if book["status"] != "ready":
        raise HTTPException(status.HTTP_409_CONFLICT, "Book is not ready yet")
    if body.page_end > (book["pages_count"] or 0):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Page is out of range")
    rows = await db.fetch_all(
        select(Page.page_no, Page.text)
        .where(
            Page.book_id == book_id,
            Page.page_no >= body.page_start,
            Page.page_no <= body.page_end,
        )
        .order_by(Page.page_no)
    )
    text = learning.book_text(rows)
    if not text:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "These pages have no text")
    return text


@router.get("/chapters", response_model=list[ChapterOut])
async def list_chapters(book_id: uuid.UUID, user: CurrentUser, db: DB) -> list[dict]:
    book = await _own_book(db, user, book_id)
    toc = await db.fetch_val(select(Book.toc).where(Book.id == book_id, Book.user_id == user))
    return learning.chapters(toc, book["pages_count"] or 0)


@router.post("/summary", response_model=SummaryOut)
async def summarize(book_id: uuid.UUID, body: RangeIn, user: CurrentUser, db: DB) -> dict:
    text = await _range_text(db, user, book_id, body)
    try:
        summary, _ = await clients.chat(learning.summary_messages(text))
    except Exception as e:
        log.exception("summary failed for book %s", book_id)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, UNAVAILABLE) from e
    allowed = set(range(body.page_start, body.page_end + 1))
    return {"summary": summary, "citations": tutor.parse_citations(summary, allowed)}


@router.post("/quiz", response_model=QuizOut)
async def make_quiz(book_id: uuid.UUID, body: QuizIn, user: CurrentUser, db: DB) -> dict:
    text = await _range_text(db, user, book_id, body)
    try:
        raw, _ = await clients.chat(learning.quiz_messages(text, body.count), json=True)
        questions = learning.parse_quiz(raw, body.page_start, body.page_end, body.count)
    except Exception as e:
        log.exception("quiz failed for book %s", book_id)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, UNAVAILABLE) from e
    return {"questions": questions}
