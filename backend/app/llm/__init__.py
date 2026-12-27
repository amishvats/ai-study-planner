import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession, Now
from app.llm.client import LLMClient, LLMError, LLMNotConfigured, OpenRouterClient

_transport: httpx.AsyncBaseTransport | None = None   # tests point this at a fake server


def get_llm(user: CurrentUser, db: DbSession, now: Now) -> LLMClient:
    """FastAPI dependency. Tests replace it with a fake that returns canned answers."""
    if not settings.openrouter_api_key:
        raise LLMNotConfigured()
    from app.services.ai_usage import charge_request

    async def meter() -> None:
        # A separate session on the same database, so the count is saved even if the endpoint later fails.
        async with AsyncSession(bind=db.bind, expire_on_commit=False) as s:
            await charge_request(s, user.id, now)

    return OpenRouterClient(
        settings.openrouter_api_key,
        settings.openrouter_model,
        settings.openrouter_base_url,
        settings.llm_timeout_seconds,
        transport=_transport,
        fallbacks=tuple(m.strip() for m in settings.openrouter_fallback_models.split(",") if m.strip()),
        before_request=meter,
    )


__all__ = ["get_llm", "LLMClient", "LLMError", "LLMNotConfigured", "OpenRouterClient"]
