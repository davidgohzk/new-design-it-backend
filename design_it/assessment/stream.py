"""Turns a running assessment into server-sent events: `progress` for each check, then `result` or `error`."""

import asyncio
import logging
from collections.abc import AsyncIterator

from django.conf import settings

from design_it.core.errors import ApiError, error_body
from design_it.core.sse import HEARTBEAT, event
from design_it.llm.client import LLM

from .pipeline import run_assessment
from .serializers import ResultSerializer
from .submission import Submission

logger = logging.getLogger("design_it.assessment")

HEARTBEAT_SECONDS = 15
_running = 0


def check_capacity() -> None:
    if _running >= settings.MAX_RUNNING_ASSESSMENTS:
        message = "Many designs are being assessed right now. Please submit again in a minute."
        raise ApiError(503, "busy", message, headers={"Retry-After": "60"})


async def assessment_events(submission: Submission, llm: LLM) -> AsyncIterator[str]:
    global _running
    events: asyncio.Queue[str | None] = asyncio.Queue()

    async def run() -> None:
        try:
            completed = await run_assessment(
                submission, llm, lambda check, status: events.put_nowait(event("progress", {"check": check, "status": status}))
            )
            events.put_nowait(event("result", ResultSerializer(completed).data))
        except ApiError as error:
            events.put_nowait(event("error", error_body(error.code, error.message)["error"]))
        except Exception:
            # The response has started, so Django's own 500 page can no longer be sent.
            logger.exception("The assessment crashed")
            events.put_nowait(event("error", {"code": "server_error", "message": "The assessment failed. Please retry."}))
        events.put_nowait(None)

    _running += 1
    task = asyncio.create_task(run())
    try:
        while True:
            try:
                message = await asyncio.wait_for(events.get(), HEARTBEAT_SECONDS)
            except TimeoutError:
                message = HEARTBEAT
            if message is None:
                return
            yield message
    finally:
        # Also reached when the engineer closes the page, which must stop the remaining AI calls.
        _running -= 1
        task.cancel()
