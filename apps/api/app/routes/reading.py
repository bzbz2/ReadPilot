"""Reading progress ("continue where I left off") and bookmarks. Scoped to the signed-in user."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.auth import CurrentUser
from app.db import Database, get_db
from app.models import Bookmark, ReadingProgress
from app.routes.books import _own_book
from app.routes.reviews import mark_active

router = APIRouter(tags=["reading"])
DB = Annotated[Database, Depends(get_db)]


class ProgressIn(BaseModel):
    last_page: int = Field(ge=1)
    device: str | None = Field(default=None, max_length=50)


class ProgressOut(BaseModel):
    last_page: int
    percent: float
    updated_at: datetime | None


class RecentOut(ProgressOut):
    book_id: uuid.UUID


class BookmarkIn(BaseModel):
    page_no: int = Field(ge=1)
    label: str | None = Field(default=None, max_length=100)


class BookmarkOut(BaseModel):
    id: uuid.UUID
    page_no: int
    label: str | None
    created_at: datetime


async def _ready_book(db: Database, user: str, book_id: uuid.UUID, page: int) -> dict:
    book = await _own_book(db, user, book_id)
    if book["status"] != "ready":
        raise HTTPException(status.HTTP_409_CONFLICT, "Book is not ready yet")
    if page > (book["pages_count"] or 0):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Page is out of range")
    return book


@router.get("/reading", response_model=list[RecentOut])
async def recent(user: CurrentUser, db: DB) -> list[dict]:
    return await db.fetch_all(
        select(
            ReadingProgress.book_id,
            ReadingProgress.last_page,
            ReadingProgress.percent,
            ReadingProgress.updated_at,
        )
        .where(ReadingProgress.user_id == user)
        .order_by(ReadingProgress.updated_at.desc())
    )


@router.get("/books/{book_id}/progress", response_model=ProgressOut)
async def get_progress(book_id: uuid.UUID, user: CurrentUser, db: DB) -> dict:
    await _own_book(db, user, book_id)
    row = await db.fetch_one(
        select(
            ReadingProgress.last_page, ReadingProgress.percent, ReadingProgress.updated_at
        ).where(ReadingProgress.user_id == user, ReadingProgress.book_id == book_id)
    )
    return row or {"last_page": 1, "percent": 0.0, "updated_at": None}


@router.put("/books/{book_id}/progress", response_model=ProgressOut)
async def save_progress(book_id: uuid.UUID, body: ProgressIn, user: CurrentUser, db: DB) -> dict:
    book = await _ready_book(db, user, book_id, body.last_page)
    percent = round(100 * body.last_page / book["pages_count"], 1)
    values = {"last_page": body.last_page, "percent": percent, "device": body.device}
    stmt = (
        pg_insert(ReadingProgress)
        .values(user_id=user, book_id=book_id, **values)
        .on_conflict_do_update(
            index_elements=["user_id", "book_id"], set_={**values, "updated_at": func.now()}
        )
        .returning(ReadingProgress.last_page, ReadingProgress.percent, ReadingProgress.updated_at)
    )
    rows = await db.transaction([stmt, mark_active(user)])
    return rows[0][0]


@router.get("/books/{book_id}/bookmarks", response_model=list[BookmarkOut])
async def list_bookmarks(book_id: uuid.UUID, user: CurrentUser, db: DB) -> list[dict]:
    await _own_book(db, user, book_id)
    return await db.fetch_all(
        select(Bookmark.id, Bookmark.page_no, Bookmark.label, Bookmark.created_at)
        .where(Bookmark.user_id == user, Bookmark.book_id == book_id)
        .order_by(Bookmark.page_no, Bookmark.created_at)
    )


@router.post(
    "/books/{book_id}/bookmarks", status_code=status.HTTP_201_CREATED, response_model=BookmarkOut
)
async def add_bookmark(book_id: uuid.UUID, body: BookmarkIn, user: CurrentUser, db: DB) -> dict:
    await _ready_book(db, user, book_id, body.page_no)
    label = (body.label or "").strip() or None
    return await db.fetch_one(  # type: ignore[return-value]
        insert(Bookmark)
        .values(user_id=user, book_id=book_id, page_no=body.page_no, label=label)
        .returning(Bookmark.id, Bookmark.page_no, Bookmark.label, Bookmark.created_at)
    )


@router.delete("/books/{book_id}/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bookmark(
    book_id: uuid.UUID, bookmark_id: uuid.UUID, user: CurrentUser, db: DB
) -> None:
    deleted = await db.execute(
        delete(Bookmark).where(
            Bookmark.id == bookmark_id, Bookmark.book_id == book_id, Bookmark.user_id == user
        )
    )
    if not deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bookmark not found")
