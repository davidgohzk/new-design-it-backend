"""Refuses POST bodies without a length or over the limit, before Django reads them.

This wraps the ASGI app rather than being Django middleware because Django's ASGI handler reads the
whole body into a temp file, with no size cap, before any middleware runs.
"""

import json

from django.conf import settings

from .errors import error_body

MAX_BODY_BYTES = 512_000


class BodySizeLimit:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST":
            headers = dict(scope["headers"])
            length = headers.get(b"content-length")
            if length is None:
                await _reject(send, headers, 411, "length_required", "Requests must include a Content-Length header.")
                return
            if not length.isdigit() or int(length) > MAX_BODY_BYTES:
                await _reject(send, headers, 413, "payload_too_large", "The request is too large.")
                return
        await self.app(scope, receive, send)


def _cors_headers(origin: bytes | None) -> list[tuple[bytes, bytes]]:
    # This reply never reaches the CORS middleware, so without these the browser hides the status.
    if origin is None:
        return []
    if settings.CORS_ALLOW_ALL_ORIGINS:
        return [(b"access-control-allow-origin", b"*")]
    if origin.decode("latin-1") in settings.CORS_ALLOWED_ORIGINS:
        return [(b"access-control-allow-origin", origin), (b"vary", b"origin")]
    return []


async def _reject(send, headers: dict[bytes, bytes], status: int, code: str, message: str) -> None:
    body = json.dumps(error_body(code, message)).encode()
    response_headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": status, "headers": response_headers + _cors_headers(headers.get(b"origin"))})
    await send({"type": "http.response.body", "body": body})
