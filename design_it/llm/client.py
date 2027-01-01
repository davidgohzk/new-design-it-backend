from dataclasses import dataclass
from functools import cache

import httpx2
import openai
from django.conf import settings

from design_it.core.errors import ApiError

# A completion sends nothing until the whole reply is generated, so the read timeout is long.
COMPLETION_TIMEOUT = httpx2.Timeout(connect=10.0, read=180.0, write=30.0, pool=10.0)


@dataclass(frozen=True)
class LLM:
    client: openai.AsyncOpenAI
    model: str


@cache
def _client() -> openai.AsyncOpenAI:
    return openai.AsyncOpenAI(
        api_key=settings.SOCLAAS_API_KEY,
        base_url=settings.SOCLAAS_BASE_URL,
        timeout=COMPLETION_TIMEOUT,
        max_retries=1,
    )


def get_llm() -> LLM:
    if not settings.SOCLAAS_API_KEY:
        raise ApiError(503, "no_server_key", "The server has no SoCLaaS API key configured.")
    return LLM(_client(), settings.SOCLAAS_MODEL)
