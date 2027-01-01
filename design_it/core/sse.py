"""Server-sent events: one response that stays open and delivers messages as they happen."""

import json
from collections.abc import AsyncIterator

from django.http import StreamingHttpResponse

# Ignored by the browser; it keeps proxies from closing a quiet connection.
HEARTBEAT = ": waiting\n\n"


def event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def event_stream(events: AsyncIterator[str]) -> StreamingHttpResponse:
    """`events` must be async: Django would collect a plain iterator whole before sending anything."""
    response = StreamingHttpResponse(events, content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    # Tells nginx-style proxies to pass each event on at once.
    response["X-Accel-Buffering"] = "no"
    return response
