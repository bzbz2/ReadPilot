import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Enum, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, book_fk, user_fk

BOOK_STATUS = Enum("uploading", "processing", "ready", "failed", name="book_status")


class Book(UUIDPk, CreatedAt, Base):
    __tablename__ = "books"

    user_id: Mapped[str] = user_fk()
    title: Mapped[str] = mapped_column(String, nullable=False)
    author: Mapped[str | None] = mapped_column(String)
    file_key: Mapped[str] = mapped_column(String, nullable=False)  # R2 object key
    file_size: Mapped[int | None] = mapped_column(Integer)
    pages_count: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(BOOK_STATUS, server_default="uploading", nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    toc: Mapped[list[Any] | None] = mapped_column(JSONB)
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Page(UUIDPk, Base):
    __tablename__ = "pages"
    __table_args__ = (UniqueConstraint("book_id", "page_no", name="uq_pages_book_page"),)

    book_id: Mapped[uuid.UUID] = book_fk()
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, server_default="", nullable=False)
    has_visuals: Mapped[bool] = mapped_column(server_default="false", nullable=False)
    image_key: Mapped[str | None] = mapped_column(String)  # R2 key, rendered on demand


class Chunk(UUIDPk, Base):
    """Chunk text lives in Pinecone metadata; this table tracks ids/pages."""

    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("book_id", "chunk_no", name="uq_chunks_book_chunk"),)

    book_id: Mapped[uuid.UUID] = book_fk()
    chunk_no: Mapped[int] = mapped_column(Integer, nullable=False)
    pinecone_id: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    chapter: Mapped[str | None] = mapped_column(String)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)


class ReadingProgress(Base):
    __tablename__ = "reading_progress"

    user_id: Mapped[str] = user_fk(primary_key=True)
    book_id: Mapped[uuid.UUID] = book_fk(primary_key=True)
    last_page: Mapped[int] = mapped_column(Integer, server_default="1", nullable=False)
    scroll_position: Mapped[float] = mapped_column(server_default="0", nullable=False)
    audio_position: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    percent: Mapped[float] = mapped_column(server_default="0", nullable=False)
    device: Mapped[str | None] = mapped_column(String)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Bookmark(UUIDPk, CreatedAt, Base):
    __tablename__ = "bookmarks"
    __table_args__ = (Index("ix_bookmarks_user_book", "user_id", "book_id"),)

    user_id: Mapped[str] = user_fk()
    book_id: Mapped[uuid.UUID] = book_fk()
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str | None] = mapped_column(String)


class Highlight(UUIDPk, CreatedAt, Base):
    __tablename__ = "highlights"

    user_id: Mapped[str] = user_fk()
    book_id: Mapped[uuid.UUID] = book_fk()
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)


class StuckPoint(UUIDPk, CreatedAt, Base):
    __tablename__ = "stuck_points"

    user_id: Mapped[str] = user_fk()
    book_id: Mapped[uuid.UUID] = book_fk()
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
