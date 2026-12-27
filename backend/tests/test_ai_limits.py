import json

import httpx
import pytest

import app.llm
from app.core.config import settings
from tests.conftest import at, make_user, seed_student

GOOD = {"units": [{"title": "Trees", "topics": [{"title": "BST", "estimated_minutes": 45, "difficulty": 2}]}]}
TEXT = "Unit 1: Trees. Binary trees, BST, AVL trees. Unit 2: Graphs. BFS, DFS, shortest paths."


@pytest.fixture
def ai(monkeypatch):
    """A 'real' OpenRouter client talking to a fake server. `ai["calls"]` counts requests that reached it."""
    state = {"calls": 0, "answers": []}

    def handler(req: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        content = state["answers"].pop(0) if state["answers"] else json.dumps(GOOD)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(settings, "openrouter_api_key", "test-key")
    monkeypatch.setattr(app.llm, "_transport", httpx.MockTransport(handler))
    return state


async def preview(client, h, sid):
    return await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT}, headers=h)


async def usage(client, h) -> dict:
    return (await client.get("/ai/usage", headers=h)).json()


async def test_usage_starts_full_and_counts_each_call(client, ai):
    h, sid = await seed_student(client)
    assert await usage(client, h) == {"enabled": True, "used": 0, "limit": 10, "remaining": 10, "app_full": False}
    assert (await preview(client, h, sid)).status_code == 200
    u = await usage(client, h)
    assert (u["used"], u["remaining"]) == (1, 9)


async def test_a_retry_after_a_bad_answer_counts_as_two_requests(client, ai):
    h, sid = await seed_student(client)
    ai["answers"] = ["not json"]   # first answer unreadable -> the client asks again
    assert (await preview(client, h, sid)).status_code == 200
    assert ai["calls"] == 2 and (await usage(client, h))["used"] == 2


async def test_user_limit_blocks_before_calling_the_ai(client, ai, monkeypatch):
    monkeypatch.setattr(settings, "ai_requests_per_user_per_day", 2)
    h, sid = await seed_student(client)
    assert (await preview(client, h, sid)).status_code == 200
    assert (await preview(client, h, sid)).status_code == 200
    r = await preview(client, h, sid)
    assert r.status_code == 429 and "2 AI requests" in r.json()["detail"]
    assert ai["calls"] == 2   # the blocked request never reached the AI
    assert (await usage(client, h))["remaining"] == 0


async def test_limits_are_per_user(client, ai, monkeypatch):
    monkeypatch.setattr(settings, "ai_requests_per_user_per_day", 1)
    a, sid_a = await seed_student(client, "a@example.com")
    assert (await preview(client, a, sid_a)).status_code == 200
    assert (await preview(client, a, sid_a)).status_code == 429
    b, sid_b = await seed_student(client, "b@example.com")
    assert (await preview(client, b, sid_b)).status_code == 200


async def test_app_wide_cap_stops_everyone(client, ai, monkeypatch):
    monkeypatch.setattr(settings, "ai_requests_per_day_total", 2)
    a, sid_a = await seed_student(client, "a@example.com")
    b, sid_b = await seed_student(client, "b@example.com")
    assert (await preview(client, a, sid_a)).status_code == 200
    assert (await preview(client, b, sid_b)).status_code == 200
    r = await preview(client, a, sid_a)
    assert r.status_code == 429 and "whole app" in r.json()["detail"]
    u = await usage(client, a)
    assert u["app_full"] is True and u["remaining"] == 0 and u["used"] == 1


async def test_limit_resets_the_next_day(client, ai, clock, monkeypatch):
    monkeypatch.setattr(settings, "ai_requests_per_user_per_day", 1)
    h, sid = await seed_student(client)
    assert (await preview(client, h, sid)).status_code == 200
    assert (await preview(client, h, sid)).status_code == 429
    clock["now"] = at(5, 0)   # just after midnight IST, next day
    assert (await usage(client, h))["remaining"] == 1
    assert (await preview(client, h, sid)).status_code == 200


async def test_not_configured_means_disabled_not_an_error(client):
    h = await make_user(client)
    u = await usage(client, h)
    assert u["enabled"] is False and u["used"] == 0


async def test_usage_requires_login(client):
    assert (await client.get("/ai/usage")).status_code == 401
