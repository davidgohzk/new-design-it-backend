import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import httpx2


@dataclass
class FakeState:
    content: str | None = '{"ok": true}'
    # "length" when the reply was cut off at max_tokens.
    finish_reason: str = "stop"
    # When set, answers each call instead of `content`; may return an exception to raise.
    responder: Callable[[dict[str, Any]], str | Exception] | None = None
    error_before: Exception | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)
    # How long each call takes, and the most that were ever running together.
    delay: float = 0
    active: int = 0
    most_active: int = 0


class FakeCompletions:
    def __init__(self, client: "FakeClient") -> None:
        self._client = client

    async def create(self, **kwargs):
        state = self._client.state
        state.calls.append({"api_key": self._client.api_key, **kwargs})
        state.active += 1
        state.most_active = max(state.most_active, state.active)
        try:
            await asyncio.sleep(state.delay)
        finally:
            state.active -= 1
        if state.error_before:
            raise state.error_before
        content = state.content
        if state.responder:
            content = state.responder(kwargs)
            if isinstance(content, Exception):
                raise content
        return SimpleNamespace(model="model-that-answered", choices=[SimpleNamespace(finish_reason=state.finish_reason, message=SimpleNamespace(content=content))])


class FakeClient:
    """Stands in for AsyncOpenAI: records each call and the API key it was made with."""

    def __init__(self, state: FakeState, api_key: str | None) -> None:
        self.state = state
        self.api_key = api_key
        self.chat = SimpleNamespace(completions=FakeCompletions(self))


UPSTREAM_REQUEST = httpx2.Request("POST", "http://soclaas.test/v1/chat/completions")


def status_error(cls, status: int, headers: dict[str, str] | None = None) -> Exception:
    response = httpx2.Response(status, request=UPSTREAM_REQUEST, headers=headers)
    return cls("upstream said no", response=response, body=None)
