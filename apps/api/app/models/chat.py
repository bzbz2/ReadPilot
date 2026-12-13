import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, user_fk


class Conversation(UUIDPk, CreatedAt, Base):
    __tablename__ = "conversations"

    user_id: Mapped[str] = user_fk()
    # Nullable: brief "Ask about this" conversations have no book
    book_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("books.id", ondelete="CASCADE"), index=True
    )
    news_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("news_items.id", ondelete="SET NULL")
    )


class Message(UUIDPk, CreatedAt, Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_conv_created", "conversation_id", "created_at"),)

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String, nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page_ref: Mapped[int | None] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String, server_default="text", nullable=False)
    citations: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    tokens: Mapped[int | None] = mapped_column(Integer)
    feedback: Mapped[int | None] = mapped_column(SmallInteger)  # 1 / -1


class QuizItem(UUIDPk, CreatedAt, Base):
    """A quiz question the user got wrong, asked again after 1, 3 and 7 days (spec 007).

    `step` 0-2 = learning (next review at `next_review_at`), 3 = mastered (no due date).
    `answer` is the right option's text; `ease` is unused.
    """

    __tablename__ = "quiz_items"

    user_id: Mapped[str] = user_fk()
    book_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("books.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chapter: Mapped[str | None] = mapped_column(String)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ease: Mapped[float] = mapped_column(server_default="2.5", nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSONB)
    answer_index: Mapped[int | None] = mapped_column(SmallInteger)
    explanation: Mapped[str | None] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    step: Mapped[int] = mapped_column(SmallInteger, server_default="0", nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ActivityDay(Base):
    """One row per user per (UTC) day with reading or review activity: the streak."""

    __tablename__ = "activity_days"

    user_id: Mapped[str] = user_fk(primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
