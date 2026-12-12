"""Book upload, status and page text. Every query is limited to the signed-in user's books."""

import asyncio
import uuid
from datetime import datetime
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import delete, insert, select

from app import clients
from app.auth import CurrentUser
from app.db import Database, get_db
from app.ingest import process_book
from app.models import Book, Chunk, Page

router = APIRouter(prefix="/books", tags=["books"])

DB = Annotated[Database, Depends(get_db)]
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
BOOK_COLS = (
    Book.id,
    Book.title,
    Book.author,
    Book.status,
    Book.error,
    Book.pages_count,
    Book.created_at,
)


class BookOut(BaseModel):
    id: uuid.UUID
    title: str
    author: str | None
    status: str
    error: str | None
    pages_count: int | None
    created_at: datetime


class PageOut(BaseModel):
    page_no: int
    text: str


async def _own_book(db: Database, user: str, book_id: uuid.UUID) -> dict:
    row = await db.fetch_one(
        select(*BOOK_COLS, Book.file_key).where(Book.id == book_id, Book.user_id == user)
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Book not found")
    return row


@router.post("", status_code=status.HTTP_201_CREATED, response_model=BookOut)
async def upload_book(
    user: CurrentUser,
    db: DB,
    background: BackgroundTasks,
    file: UploadFile,
    title: Annotated[str | None, Form(max_length=200)] = None,
) -> dict:
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Max file size is 50 MB")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF files are supported for now"
        )
    name = (title or PurePath(file.filename or "").stem).strip()[:200] or "Untitled"

    book_id = uuid.uuid4()
    key = f"books/{user}/{book_id}.pdf"
    await clients.r2_put(key, data, "application/pdf")
    row = await db.fetch_one(
        insert(Book)
        .values(id=book_id, user_id=user, title=name, file_key=key, file_size=len(data))
        .returning(*BOOK_COLS)
    )
    background.add_task(process_book, db, book_id, user, data)
    return row  # type: ignore[return-value]


@router.get("", response_model=list[BookOut])
async def list_books(user: CurrentUser, db: DB) -> list[dict]:
    return await db.fetch_all(
        select(*BOOK_COLS).where(Book.user_id == user).order_by(Book.created_at.desc())
    )


@router.get("/{book_id}", response_model=BookOut)
async def get_book(book_id: uuid.UUID, user: CurrentUser, db: DB) -> dict:
    return await _own_book(db, user, book_id)


@router.get("/{book_id}/pages/{page_no}", response_model=PageOut)
async def get_page(book_id: uuid.UUID, page_no: int, user: CurrentUser, db: DB) -> dict:
    await _own_book(db, user, book_id)
    row = await db.fetch_one(
        select(Page.page_no, Page.text).where(Page.book_id == book_id, Page.page_no == page_no)
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found")
    return row


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(book_id: uuid.UUID, user: CurrentUser, db: DB) -> None:
    book = await _own_book(db, user, book_id)
    ids = [
        r["pinecone_id"]
        for r in await db.fetch_all(select(Chunk.pinecone_id).where(Chunk.book_id == book_id))
    ]
    if ids:
        index = clients.pinecone_index()
        for i in range(0, len(ids), 1000):
            await asyncio.to_thread(index.delete, ids=ids[i : i + 1000], namespace=user)
    await clients.r2_delete(book["file_key"])
    await db.execute(delete(Book).where(Book.id == book_id, Book.user_id == user))
