import httpx
import pytest

from app.core.config import settings
from app.services import videos as svc
from tests.conftest import make_user, seed_student


@pytest.fixture
def fake_youtube(monkeypatch):
    calls: list[str] = []

    async def fake_fetch(query: str, api_key: str):
        calls.append(query)
        return [{"video_id": "abc123", "title": "Stacks in 10 minutes", "channel": "Edu", "thumbnail": "http://img/1.jpg"}]

    monkeypatch.setattr(svc, "fetch_youtube", fake_fetch)
    monkeypatch.setattr(settings, "youtube_api_key", "test-key")
    return calls


async def first_topic(client, h, sid):
    return (await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]["topics"][0]["id"]


async def test_without_key_returns_search_link(client):
    h, sid = await seed_student(client, topics=1)
    r = await client.get(f"/topics/{await first_topic(client, h, sid)}/videos", headers=h)
    body = r.json()
    assert r.status_code == 200 and body["configured"] is False and body["videos"] == []
    assert body["search_url"].startswith("https://www.youtube.com/results?search_query=")
    assert "Topic+1" in body["search_url"]


async def test_videos_are_fetched_then_served_from_cache(client, fake_youtube):
    h, sid = await seed_student(client, topics=1)
    tid = await first_topic(client, h, sid)
    first = (await client.get(f"/topics/{tid}/videos", headers=h)).json()
    second = (await client.get(f"/topics/{tid}/videos", headers=h)).json()
    assert first["videos"][0]["url"] == "https://www.youtube.com/watch?v=abc123"
    assert second == first
    assert len(fake_youtube) == 1                      # the second call never touched YouTube


async def test_cache_is_shared_between_users(client, fake_youtube):
    h1, sid1 = await seed_student(client, "one@example.com", topics=1)
    h2, sid2 = await seed_student(client, "two@example.com", topics=1)   # same subject/topic names
    await client.get(f"/topics/{await first_topic(client, h1, sid1)}/videos", headers=h1)
    await client.get(f"/topics/{await first_topic(client, h2, sid2)}/videos", headers=h2)
    assert len(fake_youtube) == 1


async def test_failures_give_a_message_and_are_not_cached(client, monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", "test-key")
    attempts = []

    async def failing(query, api_key):
        attempts.append(query)
        raise svc.VideoSearchError("Today's free YouTube search limit is used up. It resets daily.")

    monkeypatch.setattr(svc, "fetch_youtube", failing)
    h, sid = await seed_student(client, topics=1)
    tid = await first_topic(client, h, sid)
    body = (await client.get(f"/topics/{tid}/videos", headers=h)).json()
    assert body["videos"] == [] and "limit" in body["message"] and body["search_url"]
    await client.get(f"/topics/{tid}/videos", headers=h)
    assert len(attempts) == 2                          # a failure is retried, not remembered


async def test_other_users_topic_is_404(client, fake_youtube):
    h1, sid1 = await seed_student(client, "one@example.com", topics=1)
    h2 = await make_user(client, "two@example.com")
    r = await client.get(f"/topics/{await first_topic(client, h1, sid1)}/videos", headers=h2)
    assert r.status_code == 404 and fake_youtube == []


async def test_requires_login(client):
    assert (await client.get("/topics/1/videos")).status_code == 401


@pytest.mark.parametrize("status,reason,expected", [
    (403, "quotaExceeded", "limit is used up"),
    (403, "forbidden", "rejected the API key"),
    (400, "keyInvalid", "not valid"),
    (500, "", "problem"),
])
async def test_fetch_youtube_maps_http_errors(monkeypatch, status, reason, expected):
    def handler(request):
        return httpx.Response(status, json={"error": {"errors": [{"reason": reason}]}})

    real = httpx.AsyncClient
    monkeypatch.setattr(svc.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    with pytest.raises(svc.VideoSearchError, match=expected):
        await svc.fetch_youtube("q", "k")


async def test_fetch_youtube_parses_items(monkeypatch):
    payload = {"items": [
        {"id": {"videoId": "v1"}, "snippet": {"title": "T", "channelTitle": "C", "thumbnails": {"medium": {"url": "u"}}}},
        {"id": {}, "snippet": {"title": "no id"}},
    ]}
    real = httpx.AsyncClient
    monkeypatch.setattr(svc.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)), **kw))
    assert await svc.fetch_youtube("q", "k") == [{"video_id": "v1", "title": "T", "channel": "C", "thumbnail": "u"}]
