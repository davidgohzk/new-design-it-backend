"""The one error shape every response uses: {"error": {"code", "message"}}."""

import math

from django.http import Http404, JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.settings import api_settings


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def _first_error(detail, path: tuple[str, ...] = ()) -> tuple[tuple[str, ...], str] | None:
    if isinstance(detail, dict):
        for key, value in detail.items():
            found = _first_error(value, path if key == api_settings.NON_FIELD_ERRORS_KEY else (*path, str(key)))
            if found:
                return found
        return None
    if isinstance(detail, list):
        for index, value in enumerate(detail):
            found = _first_error(value, (*path, str(index)) if isinstance(value, dict | list) else path)
            if found:
                return found
        return None
    return path, str(detail)


def validation_message(detail) -> str:
    """The first problem, as `field.0.name: reason`, so the caller sees where without a full error tree."""
    found = _first_error(detail)
    if not found:
        return "The request is invalid."
    path, message = found
    return f"{'.'.join(path)}: {message}" if path else message


def exception_handler(exc, _context):
    if isinstance(exc, ApiError):
        return Response(error_body(exc.code, exc.message), status=exc.status, headers=exc.headers)
    if isinstance(exc, exceptions.ValidationError):
        return Response(error_body("invalid_request", validation_message(exc.detail)), status=400)
    if isinstance(exc, exceptions.ParseError):
        return Response(error_body("invalid_json", "The request body is not valid JSON."), status=400)
    if isinstance(exc, exceptions.Throttled):
        return Response(
            error_body("rate_limited", "Too many requests. Please wait a moment and try again."),
            status=429,
            headers={"Retry-After": str(max(1, math.ceil(exc.wait or 1)))},
        )
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    if isinstance(exc, exceptions.APIException):
        return Response(error_body(exc.default_code, str(exc.detail)), status=exc.status_code)
    # Anything else is a bug: Django logs it and answers with server_error below.
    return None


def not_found(_request, exception):  # Django passes it by this keyword name.
    return JsonResponse(error_body("not_found", "Not found."), status=404)


def server_error(_request):
    return JsonResponse(error_body("server_error", "The server hit an unexpected error. Please retry."), status=500)
