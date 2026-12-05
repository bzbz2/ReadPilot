import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, user_fk


class Topic(UUIDPk, Base):
    __tablename__ = "topics"

    name: Mapped[str] = mapped_column(String, nullable=False)
    slug: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    # Custom topics are user-created; built-in topics have created_by = NULL
    created_by: Mapped[str | None] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE")
    )


class UserTopic(Base):
    __tablename__ = "user_topics"

    user_id: Mapped[str] = user_fk(primary_key=True)
    topic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True
    )


class NewsItem(UUIDPk, Base):
    __tablename__ = "news_items"

    url: Mapped[str] = mapped_column(Text, nullable=False)
    url_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    summary: Mapped[str | None] = mapped_column(Text)
    why_it_matters: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # {topic_slug: text}
    topic_ids: Mapped[list[uuid.UUID] | None] = mapped_column(ARRAY(UUID(as_uuid=True)))
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    embedding_id: Mapped[str | None] = mapped_column(String)


class Digest(UUIDPk, CreatedAt, Base):
    __tablename__ = "digests"
    __table_args__ = (UniqueConstraint("user_id", "date", name="uq_digests_user_date"),)

    user_id: Mapped[str] = user_fk()
    date: Mapped[date] = mapped_column(Date, nullable=False)
    item_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NewsFeedback(CreatedAt, Base):
    __tablename__ = "news_feedback"

    user_id: Mapped[str] = user_fk(primary_key=True)
    news_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("news_items.id", ondelete="CASCADE"), primary_key=True
    )
    vote: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 1 / -1
