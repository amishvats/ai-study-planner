from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# The engine owns the pool of database connections. Create it once per process.
engine = create_async_engine(settings.database_url, echo=False)

# A factory that makes AsyncSession objects (one "conversation" with the DB).
# expire_on_commit=False: by default SQLAlchemy marks every object as stale after
# commit(), and touching one afterwards triggers a lazy reload. Async can't do
# implicit I/O, so that would raise MissingGreenlet. We turn the behaviour off.
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """All ORM models inherit from this. Alembic reads Base.metadata."""


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request, closed afterwards."""
    async with SessionLocal() as session:
        yield session
