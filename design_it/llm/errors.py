import logging

import openai

from design_it.core.errors import ApiError

logger = logging.getLogger("design_it.llm")


def upstream_error(exc: Exception) -> ApiError:
    """Translate an SDK error without passing upstream text through (it can echo part of the key)."""
    logger.warning("Upstream call failed: %s (status=%s)", type(exc).__name__, getattr(exc, "status_code", None))

    if isinstance(exc, openai.AuthenticationError | openai.PermissionDeniedError):
        return ApiError(502, "server_key_rejected", "The server's SoCLaaS key was rejected. Please contact the site owner.")
    if isinstance(exc, openai.RateLimitError):
        retry_after = exc.response.headers.get("retry-after")
        return ApiError(
            429,
            "upstream_rate_limited",
            "The AI service is rate limiting requests. Please wait and retry.",
            headers={"Retry-After": retry_after} if retry_after else None,
        )
    if isinstance(exc, openai.APITimeoutError):
        return ApiError(504, "upstream_timeout", "The AI service took too long to respond. Please retry.")
    if isinstance(exc, openai.APIConnectionError):
        return ApiError(502, "upstream_unreachable", "The server could not reach the AI service.")
    if isinstance(exc, openai.BadRequestError | openai.UnprocessableEntityError):
        return ApiError(400, "upstream_bad_request", "The AI service rejected the request. It may be too long.")
    return ApiError(502, "upstream_error", "The AI service returned an error. Please retry.")
