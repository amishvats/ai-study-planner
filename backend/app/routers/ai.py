from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession, Now
from app.services.ai_usage import get_usage

router = APIRouter(prefix="/ai", tags=["ai"])


class AiUsageRead(BaseModel):
    enabled: bool       # False when no OPENROUTER_API_KEY is set
    used: int
    limit: int
    remaining: int      # already accounts for the app-wide limit
    app_full: bool      # the whole app's daily allowance is gone


@router.get("/usage", response_model=AiUsageRead)
async def ai_usage(db: DbSession, user: CurrentUser, now: Now) -> AiUsageRead:
    """How many AI requests this student has left today (shown next to the AI import buttons)."""
    u = await get_usage(db, user.id, now)
    return AiUsageRead(enabled=bool(settings.openrouter_api_key), used=u.used, limit=u.limit, remaining=u.remaining, app_full=u.app_used >= u.app_limit)
