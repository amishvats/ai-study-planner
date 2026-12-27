"""Daily limits on AI requests, so one student can't use up the shared free quota.

Two limits: a per-user one (resets at midnight IST, the student's "today") and an app-wide one (resets at midnight
UTC, which is when OpenRouter resets the free quota for the whole key).
"""

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import APP_TZ, settings
from app.llm.client import LLMError
from app.models import AiUsage


@dataclass
class Usage:
    used: int          # this user's requests today (IST)
    limit: int         # this user's daily limit
    app_used: int      # everyone's requests today (UTC day)
    app_limit: int

    @property
    def remaining(self) -> int:
        """How many more requests this user can make: the smaller of their own and the app-wide allowance."""
        return max(0, min(self.limit - self.used, self.app_limit - self.app_used))


def _day_starts(now: datetime) -> tuple[datetime, datetime]:
    ist = now.astimezone(APP_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    utc = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return ist, utc


async def get_usage(db: AsyncSession, user_id: int, now: datetime) -> Usage:
    ist_start, utc_start = _day_starts(now)
    used = await db.scalar(select(func.count()).select_from(AiUsage).where(AiUsage.user_id == user_id, AiUsage.created_at >= ist_start))
    app_used = await db.scalar(select(func.count()).select_from(AiUsage).where(AiUsage.created_at >= utc_start))
    return Usage(used or 0, settings.ai_requests_per_user_per_day, app_used or 0, settings.ai_requests_per_day_total)


async def charge_request(db: AsyncSession, user_id: int, now: datetime) -> None:
    """Call right before each real AI request: raises a 429 LLMError if a limit is used up, else records the request."""
    usage = await get_usage(db, user_id, now)
    if usage.used >= usage.limit:
        raise LLMError(f"You've used your {usage.limit} AI requests for today. They reset at midnight, so try again tomorrow.", 429)
    if usage.app_used >= usage.app_limit:
        raise LLMError("The free AI allowance for the whole app is used up for today. Please try again tomorrow.", 429)
    db.add(AiUsage(user_id=user_id, created_at=now))
    await db.commit()
