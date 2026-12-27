import os

# SAFETY: point the app at the TEST database before anything imports app settings.
# Environment variables override .env, so no test can ever touch the real database.
_real_url = "postgresql+asyncpg://planner:planner@localhost:5433/planner"
TEST_DB_URL = _real_url.rsplit("/", 1)[0] + "/planner_test"
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["OPENROUTER_API_KEY"] = ""   # tests must never call a real LLM
os.environ["YOUTUBE_API_KEY"] = ""      # ...or a real YouTube search
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-in-production")

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

import app.models  # noqa: E402,F401
from datetime import datetime  # noqa: E402

from app.core.config import APP_TZ  # noqa: E402
from app.core.db import Base, get_db  # noqa: E402
from app.core.deps import get_now  # noqa: E402
from app.main import app  # noqa: E402

assert TEST_DB_URL.endswith("_test"), "refusing to run tests against a non-test database"


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DB_URL, poolclass=NullPool)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def clean_tables(engine):
    """Empty every table after each test so tests can't affect each other."""
    yield
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


def at(day: int, hour: int = 8) -> datetime:
    """A moment in January 2027 (IST). at(4) is Monday 4 Jan, 08:00."""
    return datetime(2027, 1, day, hour, 0, tzinfo=APP_TZ)


@pytest.fixture
def clock() -> dict:
    """A fake clock. Tests move time with: clock["now"] = at(6)."""
    return {"now": at(4)}


@pytest_asyncio.fixture
async def client(engine, clean_tables, clock):
    maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_now] = lambda: clock["now"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def make_user(client: AsyncClient, email: str = "a@example.com", name: str = "A") -> dict[str, str]:
    """Sign up + log in; returns an Authorization header ready to use."""
    password = "supersecret1"
    r = await client.post("/auth/signup", json={"email": email, "name": name, "password": password})
    assert r.status_code == 201, r.text
    r = await client.post("/auth/login", data={"username": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}



async def seed_student(client: AsyncClient, email: str = "a@example.com", topics: int = 6, minutes: int = 60) -> tuple[dict, int]:
    """A student free 18:00-22:00 every day, with one subject holding `topics` topics. Returns (headers, subject_id)."""
    h = await make_user(client, email, "A")
    week = [{"day": d, "start": "18:00", "end": "22:00"} for d in range(7)]
    await client.put("/me/availability", json={"availability": week}, headers=h)
    sid = (await client.post("/subjects", json={"name": "DS", "credits": 4}, headers=h)).json()["id"]
    await client.post(
        f"/subjects/{sid}/units", headers=h,
        json={"title": "Unit 1", "topics": [{"title": f"Topic {i}", "estimated_minutes": minutes} for i in range(1, topics + 1)]},
    )
    return h, sid
