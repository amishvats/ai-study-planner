from datetime import date, datetime, time

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Index, Integer, String, Time
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import Mode, SessionStatus


class StudySession(Base):
    __tablename__ = "study_sessions"
    # The dashboard always asks "this user's sessions in a date range" -> index both.
    __table_args__ = (Index("ix_study_sessions_user_date", "user_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"))
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    mode: Mapped[Mode] = mapped_column(Enum(Mode, native_enum=False, length=20))
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, native_enum=False, length=20), default=SessionStatus.planned
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    plan_version: Mapped[int] = mapped_column(Integer, default=1)

    # lazy="joined": always loaded with the session in ONE query. Async can't lazy-load later.
    subject: Mapped["Subject"] = relationship(lazy="joined")
    topic: Mapped["Topic"] = relationship(lazy="joined")


class VideoCache(Base):
    """YouTube results cached by normalised query, shared across all users."""

    __tablename__ = "video_cache"

    query_key: Mapped[str] = mapped_column(String(300), primary_key=True)
    results: Mapped[list] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
