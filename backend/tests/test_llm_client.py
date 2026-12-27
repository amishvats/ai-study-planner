import json

import httpx
import pytest

from app.llm.client import LLMError, OpenRouterClient, extract_json, wire_schema
from app.schemas.extraction import ExtractedTopic, SyllabusExtraction

GOOD = {"units": [{"title": "Trees", "topics": [{"title": "BST", "estimated_minutes": 45, "difficulty": 2}]}]}


def client_with(handler) -> OpenRouterClient:
    return OpenRouterClient("key", "some/model:free", "https://example.test/api/v1", transport=httpx.MockTransport(handler))


def reply(content: str, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})


async def ask(c: OpenRouterClient) -> SyllabusExtraction:
    return await c.complete_json(system="s", user="u", schema=SyllabusExtraction)


def test_wire_schema_keeps_field_names_and_inlines_refs():
    s = wire_schema(SyllabusExtraction)
    text = json.dumps(s)
    assert "$ref" not in text and "$defs" not in text
    topic = s["properties"]["units"]["items"]["properties"]["topics"]["items"]
    assert set(topic["properties"]) == {"title", "estimated_minutes", "difficulty"}   # "title" survived
    assert topic["required"] == ["title", "estimated_minutes", "difficulty"] and topic["additionalProperties"] is False
    assert "minimum" not in text and "default" not in text


def test_extract_json_handles_fences_and_chatter():
    assert json.loads(extract_json('```json\n{"a": 1}\n```')) == {"a": 1}
    assert json.loads(extract_json('Sure! Here you go: {"a": 1} Hope that helps.')) == {"a": 1}


def test_numbers_are_coerced_and_clamped_instead_of_rejected():
    t = ExtractedTopic.model_validate({"title": "x", "estimated_minutes": "999", "difficulty": 7.0})
    assert (t.estimated_minutes, t.difficulty) == (480, 3)
    t = ExtractedTopic.model_validate({"title": "x", "estimated_minutes": None, "difficulty": "hard"})
    assert (t.estimated_minutes, t.difficulty) == (45, 2)


async def test_success_and_request_shape():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content), auth=req.headers["authorization"], url=str(req.url))
        return reply(json.dumps(GOOD))

    result = await ask(client_with(handler))
    assert result.units[0].topics[0].title == "BST"
    assert seen["auth"] == "Bearer key" and seen["url"].endswith("/chat/completions")
    assert seen["model"] == "some/model:free" and seen["provider"] == {"require_parameters": True}
    assert seen["response_format"]["type"] == "json_schema" and seen["response_format"]["json_schema"]["strict"] is True


async def test_fenced_json_is_accepted():
    assert (await ask(client_with(lambda r: reply("```json\n" + json.dumps(GOOD) + "\n```")))).units[0].title == "Trees"


async def test_invalid_answer_is_retried_once_with_feedback():
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        calls.append(body["messages"])
        return reply("not json at all") if len(calls) == 1 else reply(json.dumps(GOOD))

    assert (await ask(client_with(handler))).units
    assert len(calls) == 2 and "not valid" in calls[1][-1]["content"]


async def test_gives_up_after_two_bad_answers():
    with pytest.raises(LLMError) as e:
        await ask(client_with(lambda r: reply("nope")))
    assert e.value.status == 502 and "couldn't be read" in e.value.message


@pytest.mark.parametrize("status,expected", [(401, 503), (402, 503), (429, 429), (404, 503), (500, 502)])
async def test_http_errors_become_friendly_errors(status, expected):
    with pytest.raises(LLMError) as e:
        await ask(client_with(lambda r: httpx.Response(status, json={"error": {"code": status, "message": "boom"}})))
    assert e.value.status == expected


async def test_error_hidden_inside_a_200_response_is_still_an_error():
    with pytest.raises(LLMError) as e:
        await ask(client_with(lambda r: httpx.Response(200, json={"error": {"code": 429, "message": "slow down"}})))
    assert e.value.status == 429


async def test_timeout_and_network_errors():
    def slow(req):
        raise httpx.ReadTimeout("slow")

    def down(req):
        raise httpx.ConnectError("down")

    with pytest.raises(LLMError) as e:
        await ask(client_with(slow))
    assert e.value.status == 504
    with pytest.raises(LLMError) as e:
        await ask(client_with(down))
    assert e.value.status == 502


async def test_fallback_models_and_low_reasoning_are_sent():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return reply(json.dumps(GOOD))

    c = OpenRouterClient("k", "a/one:free", "https://example.test/api/v1", transport=httpx.MockTransport(handler), fallbacks=("b/two:free", "a/one:free", ""))
    await ask(c)
    assert seen["models"] == ["a/one:free", "b/two:free"] and "model" not in seen
    assert seen["reasoning"] == {"effort": "low"}


async def test_empty_answer_is_retried():
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(1)
        return reply("") if len(calls) == 1 else reply(json.dumps(GOOD))

    assert (await ask(client_with(handler))).units
    assert len(calls) == 2
