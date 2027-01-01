import asyncio

import openai
import pytest

from design_it.core.errors import ApiError
from design_it.llm.client import get_llm
from design_it.llm.completion import complete, parse_json_object
from tests.fakes import UPSTREAM_REQUEST, status_error

MESSAGES = [{"role": "user", "content": "Hi"}]


def failure(coroutine) -> ApiError:
    with pytest.raises(ApiError) as caught:
        asyncio.run(coroutine)
    return caught.value


def test_complete_uses_the_server_key_model_and_params(fake):
    fake.content = "Hello"
    completion = asyncio.run(complete(get_llm(), MESSAGES, temperature=0))
    assert (completion.text, completion.model) == ("Hello", "model-that-answered")
    call = fake.calls[0]
    assert (call["api_key"], call["model"], call["temperature"], call["messages"]) == ("server-test-key", "test-model", 0, MESSAGES)


def test_missing_server_key_is_reported(settings):
    settings.SOCLAAS_API_KEY = None
    with pytest.raises(ApiError) as caught:
        get_llm()
    assert (caught.value.status, caught.value.code) == (503, "no_server_key")


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (status_error(openai.AuthenticationError, 401), 502, "server_key_rejected"),
        (status_error(openai.PermissionDeniedError, 403), 502, "server_key_rejected"),
        (openai.APITimeoutError(request=UPSTREAM_REQUEST), 504, "upstream_timeout"),
        (openai.APIConnectionError(request=UPSTREAM_REQUEST), 502, "upstream_unreachable"),
        (status_error(openai.BadRequestError, 400), 400, "upstream_bad_request"),
        (status_error(openai.InternalServerError, 500), 502, "upstream_error"),
    ],
)
def test_upstream_errors_are_translated_without_upstream_text(fake, error, status, code):
    fake.error_before = error
    raised = failure(complete(get_llm(), MESSAGES))
    assert (raised.status, raised.code) == (status, code)
    assert "upstream said no" not in raised.message


def test_upstream_rate_limit_passes_retry_after(fake):
    fake.error_before = status_error(openai.RateLimitError, 429, {"retry-after": "12"})
    raised = failure(complete(get_llm(), MESSAGES))
    assert (raised.status, raised.code, raised.headers) == (429, "upstream_rate_limited", {"Retry-After": "12"})


def test_empty_reply_is_reported(fake):
    fake.content = ""
    assert failure(complete(get_llm(), MESSAGES)).code == "empty_completion"


def test_calls_past_the_cap_wait_their_turn(fake, settings):
    settings.MAX_CONCURRENT_UPSTREAM = 2
    fake.delay = 0.01

    async def five():
        return await asyncio.gather(*(complete(get_llm(), MESSAGES) for _ in range(5)))

    assert len(asyncio.run(five())) == 5
    assert fake.most_active == 2


def test_a_failed_call_frees_its_slot(fake, settings):
    settings.MAX_CONCURRENT_UPSTREAM = 1

    async def fail_then_succeed():
        fake.error_before = status_error(openai.InternalServerError, 500)
        with pytest.raises(ApiError):
            await complete(get_llm(), MESSAGES)
        fake.error_before = None
        return await asyncio.wait_for(complete(get_llm(), MESSAGES), 1)

    assert asyncio.run(fail_then_succeed()).text == '{"ok": true}'


def test_parse_json_object_accepts_a_fence_and_rejects_non_objects():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object(' {"a": 1} ') == {"a": 1}
    with pytest.raises(ValueError):
        parse_json_object("[1, 2]")
