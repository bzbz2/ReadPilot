"""Ask the tutor about a book, and read a conversation back. Scoped to the signed-in user."""

import logging
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, insert, select

from app import clients, tutor
from app.auth import CurrentUser
from app.db import Database, get_db
from app.models import Conversation, Message, Page
from app.routes.books import _own_book

log = logging.getLogger(__name__)
router = APIRouter(prefix="/books/{book_id}", tags=["chat"])

DB = Annotated[Database, Depends(get_db)]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class AskIn(BaseModel):
    question: Question
    page: int | None = Field(default=None, ge=1)
    conversation_id: uuid.UUID | None = None


class AskOut(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    answer: str
    citations: list[int]


class MessageOut(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    page_ref: int | None
    citations: list[int] | None
    created_at: datetime


async def _own_conversation(
    db: Database, user: str, book_id: uuid.UUID, conv_id: uuid.UUID
) -> None:
    found = await db.fetch_val(
        select(Conversation.id).where(
            Conversation.id == conv_id,
            Conversation.user_id == user,
            Conversation.book_id == book_id,
        )
    )
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")


@router.post("/ask", response_model=AskOut)
async def ask(book_id: uuid.UUID, body: AskIn, user: CurrentUser, db: DB) -> dict:
    book = await _own_book(db, user, book_id)
    if book["status"] != "ready":
        detail = book["error"] if book["status"] == "failed" else "Book is still processing"
        raise HTTPException(status.HTTP_409_CONFLICT, detail or "Book could not be processed")
    if body.page is not None and body.page > (book["pages_count"] or 0):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Page is out of range")

    history: list[dict[str, str]] = []
    if body.conversation_id is not None:
        await _own_conversation(db, user, book_id, body.conversation_id)
        rows = await db.fetch_all(
            select(Message.role, Message.content)
            .where(Message.conversation_id == body.conversation_id)
            .order_by(Message.created_at.desc())
            .limit(tutor.MAX_HISTORY)
        )
        history = [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    current = None
    if body.page is not None:
        text = await db.fetch_val(
            select(Page.text).where(Page.book_id == book_id, Page.page_no == body.page)
        )
        current = tutor.Passage(text or "", body.page, body.page)

    try:
        passages = await tutor.retrieve(user, book_id, body.question)
        answer, tokens = await clients.chat(
            tutor.build_messages(body.question, passages, history, current)
        )
    except Exception as e:
        log.exception("tutor failed for book %s", book_id)
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "The tutor is unavailable, please try again"
        ) from e
    citations = tutor.parse_citations(answer, tutor.context_pages(passages, current))

    conv_id = body.conversation_id or uuid.uuid4()
    answer_id = uuid.uuid4()
    stmts = []
    if body.conversation_id is None:
        stmts.append(insert(Conversation).values(id=conv_id, user_id=user, book_id=book_id))
    # clock_timestamp() differs per statement, so the question sorts before its answer
    stmts += [
        insert(Message).values(
            conversation_id=conv_id,
            role="user",
            content=body.question,
            page_ref=body.page,
            created_at=func.clock_timestamp(),
        ),
        insert(Message).values(
            id=answer_id,
            conversation_id=conv_id,
            role="assistant",
            content=answer,
            citations=citations,
            tokens=tokens,
            created_at=func.clock_timestamp(),
        ),
    ]
    await db.transaction(stmts)
    return {
        "conversation_id": conv_id,
        "message_id": answer_id,
        "answer": answer,
        "citations": citations,
    }


@router.get("/conversations/{conv_id}/messages", response_model=list[MessageOut])
async def list_messages(
    book_id: uuid.UUID, conv_id: uuid.UUID, user: CurrentUser, db: DB
) -> list[dict]:
    await _own_book(db, user, book_id)
    await _own_conversation(db, user, book_id, conv_id)
    return await db.fetch_all(
        select(
            Message.id,
            Message.role,
            Message.content,
            Message.page_ref,
            Message.citations,
            Message.created_at,
        )
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at)
    )
