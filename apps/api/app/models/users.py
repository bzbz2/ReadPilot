from datetime import date, datetime, time

from sqlalchemy import Date, DateTime, Integer, String, Time, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, user_fk


class User(CreatedAt, Base):
    __tablename__ = "users"

    # Clerk user id (e.g. "user_2abc...")
    id: Mapped[str] = mapped_column(String, primary_key=True)
    email: Mapped[str] = mapped_column(String, index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String)
    plan: Mapped[str] = mapped_column(String, server_default="free", nullable=False)
    timezone: Mapped[str] = mapped_column(String, server_default="UTC", nullable=False)
    brief_time: Mapped[time] = mapped_column(Time, server_default="07:00", nullable=False)
    brief_frequency: Mapped[str] = mapped_column(String, server_default="daily", nullable=False)


class Usage(UUIDPk, Base):
    __tablename__ = "usage"
    __table_args__ = (UniqueConstraint("user_id", "month", name="uq_usage_user_month"),)

    user_id: Mapped[str] = user_fk()
    month: Mapped[date] = mapped_column(Date, nullable=False)  # first day of month
    questions: Mapped[int] = mapped_column(Integer, server_default="0", nullable=False)
    voice_seconds: Mapped[int] = mapped_column(Integer, server_default="0", nullable=False)
    books_uploaded: Mapped[int] = mapped_column(Integer, server_default="0", nullable=False)


class Subscription(UUIDPk, CreatedAt, Base):
    __tablename__ = "subscriptions"

    user_id: Mapped[str] = user_fk()
    provider: Mapped[str] = mapped_column(String, nullable=False)
    provider_sub_id: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    plan: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    renews_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
