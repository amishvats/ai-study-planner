from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120))

    # Weekly windows, e.g. [{"day": 0, "start": "18:00", "end": "22:00"}].
    # JSON(...).with_variant(JSONB) = plain JSON generally, binary JSONB on Postgres.
    availability: Mapped[list] = mapped_column(JSON().with_variant(JSONB, "postgresql"), default=list)
    college_hours: Mapped[list] = mapped_column(JSON().with_variant(JSONB, "postgresql"), default=list)

    # The settings of the last generated plan (mode, study_until, ...), reused by one-click rebalance.
    plan_settings: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=True)

    current_streak: Mapped[int] = mapped_column(Integer, default=0)
    longest_streak: Mapped[int] = mapped_column(Integer, default=0)
    last_completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    subjects: Mapped[list["Subject"]] = relationship(back_populates="user", cascade="all, delete-orphan")


from app.models.subject import Subject  # noqa: E402  (avoids a circular import)
