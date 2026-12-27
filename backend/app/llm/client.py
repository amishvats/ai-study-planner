"""A thin wrapper around the LLM provider (OpenRouter).

The rest of the app only knows the LLMClient interface: give it a prompt and a Pydantic class, get back a
validated object. Swapping providers means writing another class with the same one method.
"""

import json
import re
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """A failure we can show to the user as-is. `status` is the HTTP status the API should answer with."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.message = message
        self.status = status


class LLMNotConfigured(LLMError):
    def __init__(self) -> None:
        super().__init__("AI parsing isn't set up. Add OPENROUTER_API_KEY to backend/.env and restart the server.", 503)


class LLMClient(Protocol):
    async def complete_json(self, *, system: str, user: str, schema: type[T]) -> T: ...


_UNSUPPORTED = {"title", "default", "minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems", "exclusiveMinimum", "exclusiveMaximum"}


def wire_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Pydantic's JSON schema, simplified for strict structured output.

    Providers differ in what they accept, so we inline every $ref, drop keywords like minimum/maxLength,
    make every property required and forbid extras. Pydantic does the real validation afterwards.
    """
    full = model.model_json_schema()
    defs = full.get("$defs", {})

    def clean(node: Any) -> Any:
        if isinstance(node, list):
            return [clean(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return clean(defs[node["$ref"].split("/")[-1]])
        out = {}
        for k, v in node.items():
            if k in _UNSUPPORTED or k == "$defs":
                continue
            # Inside "properties" the keys are FIELD NAMES (a field may legitimately be called "title"), not keywords.
            out[k] = {name: clean(sub) for name, sub in v.items()} if k == "properties" else clean(v)
        if out.get("type") == "object":
            out["required"] = list(out.get("properties", {}))
            out["additionalProperties"] = False
        return out

    return clean({k: v for k, v in full.items() if k != "$defs"})


def extract_json(text: str) -> str:
    """Models sometimes wrap JSON in ```json fences or add a sentence around it. Pull out the object."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


class OpenRouterClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str,
        timeout: float = 90,
        transport: httpx.AsyncBaseTransport | None = None,
        fallbacks: tuple[str, ...] = (),
        before_request: Callable[[], Awaitable[None]] | None = None,
    ):
        # Called before every real request (retries included); it may raise LLMError to stop the call (rate limits).
        self.before_request = before_request
        self.api_key, self.model, self.base_url, self.timeout, self.transport = api_key, model, base_url.rstrip("/"), timeout, transport
        # OpenRouter allows at most 3 models in the list.
        self.fallbacks = tuple(dict.fromkeys(m for m in fallbacks if m and m != model))[:2]

    async def complete_json(self, *, system: str, user: str, schema: type[T]) -> T:
        messages: list[dict[str, str]] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        problem = ""
        for _ in range(2):   # one retry: show the model what was wrong with its first answer
            raw = await self._chat(messages, schema)
            try:
                return schema.model_validate_json(extract_json(raw))
            except (ValidationError, ValueError) as e:
                problem = str(e)[:600]
                messages += [
                    {"role": "assistant", "content": raw or "(empty)"},
                    {"role": "user", "content": f"That reply was not valid. Problem: {problem}\nReply again with ONLY the JSON object, matching the schema."},
                ]
        raise LLMError("The AI's answer couldn't be read. Try again, or give it a smaller piece of text.", 502)

    async def _chat(self, messages: list[dict[str, str]], schema: type[BaseModel]) -> str:
        if self.before_request:
            await self.before_request()
        payload: dict[str, Any] = {
            "messages": messages,
            "temperature": 0,
            "max_tokens": 8000,
            "response_format": {"type": "json_schema", "json_schema": {"name": schema.__name__, "strict": True, "schema": wire_schema(schema)}},
            "provider": {"require_parameters": True},   # only route to models that honour the JSON schema
            # Free "thinking" models can burn the whole token budget on reasoning and return an empty answer.
            "reasoning": {"effort": "low"},
        }
        if self.fallbacks:   # OpenRouter tries these in order when the first model is down or rate-limited
            payload["models"] = [self.model, *self.fallbacks]
        else:
            payload["model"] = self.model
        headers = {"Authorization": f"Bearer {self.api_key}", "X-Title": "StudyPlanner"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as http:
                r = await http.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
        except httpx.TimeoutException:
            raise LLMError("The AI took too long to answer. Try again, or give it a smaller piece of text.", 504)
        except httpx.HTTPError:
            raise LLMError("Couldn't reach the AI service. Check your internet connection.", 502)

        try:
            body = r.json()
        except json.JSONDecodeError:
            body = {}
        error = body.get("error") if isinstance(body, dict) else None
        if r.status_code >= 400 or error:
            code = r.status_code if r.status_code >= 400 else int((error or {}).get("code") or 502)
            detail = (error or {}).get("message", "") if isinstance(error, dict) else ""
            if code in (401, 403):
                raise LLMError("The AI service rejected the API key. Check OPENROUTER_API_KEY in backend/.env.", 503)
            if code == 402:
                raise LLMError("The AI service says this key has no credits for that model.", 503)
            if code == 429:
                raise LLMError("The free AI model is busy, or today's free limit is used up. Try again in a minute.", 429)
            if code == 404:
                raise LLMError("No free AI model is available right now that supports this. Try again later, or set OPENROUTER_MODEL in backend/.env.", 503)
            raise LLMError(f"The AI service had a problem ({code}). {detail}".strip(), 502)
        try:
            return body["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            return ""
