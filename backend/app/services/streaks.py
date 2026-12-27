from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import APP_TZ
from app.models import StudySession, User
from app.models.enums import SessionStatus


def compute_streak(done_dates: set[date], today: date) -> tuple[int, int, date | None]:
    """Return (current_streak, longest_streak, last_done_date) from the days on which something was completed.

    A streak is consecutive days with at least one completed session. It is still "alive" if
    the last completed day is yesterday (today isn't over yet); a bigger gap resets it to 0.
    """
    if not done_dates:
        return 0, 0, None

    longest = run = 0
    prev: date | None = None
    for d in sorted(done_dates):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        longest = max(longest, run)
        prev = d

    anchor = today if today in done_dates else today - timedelta(days=1)
    current = 0
    while anchor in done_dates:
        current += 1
        anchor -= timedelta(days=1)
    return current, longest, max(done_dates)


async def refresh_streak(db: AsyncSession, user: User, now: datetime) -> None:
    """Recompute and store the user's streak from their completed sessions (caller commits)."""
    stamps = await db.scalars(
        select(StudySession.completed_at).where(
            StudySession.user_id == user.id,
            StudySession.status == SessionStatus.done,
            StudySession.completed_at.is_not(None),
        )
    )
    done_dates = {s.astimezone(APP_TZ).date() for s in stamps}
    user.current_streak, user.longest_streak, user.last_completed_date = compute_streak(done_dates, now.date())
