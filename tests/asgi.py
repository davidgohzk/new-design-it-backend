"""Drives the deployed ASGI app directly. Django's test client skips the body limit and hides timing."""

import asyncio
import json
import time

from config.asgi import application


async def request(path, body: bytes, headers=(), leave_after=None):
    """The status, headers, and every chunk with the time it arrived. `leave_after` is the number of
    chunks after which the client closes the page."""
    sent: list[dict] = []
    chunks: list[tuple[float, str]] = []
    left = asyncio.Event()
    received = 0

    async def receive():
        nonlocal received
        received += 1
        if received == 1:
            return {"type": "http.request", "body": body, "more_body": False}
        await left.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)
        if message["type"] == "http.response.body" and message.get("body"):
            chunks.append((time.perf_counter(), message["body"].decode()))
            if leave_after == len(chunks):
                left.set()

    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "scheme": "http",
        "http_version": "1.1",
        "headers": list(headers),
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 50000),
    }
    await application(scope, receive, send)
    start = next((message for message in sent if message["type"] == "http.response.start"), None)
    status, response_headers = (start["status"], dict(start["headers"])) if start else (None, {})
    return status, response_headers, chunks, received


def json_headers(body: bytes):
    return [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]


def read_events(chunks):
    """(name, data) for each event, leaving out heartbeats."""
    events = []
    for _at, chunk in chunks:
        for block in chunk.split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.split("\n") if line and not line.startswith(":"))
            if lines:
                events.append((lines["event"], json.loads(lines["data"])))
    return events
