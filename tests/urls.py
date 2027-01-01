"""The real routes plus stand-in endpoints for errors the real ones cannot be made to raise on request."""

from django.urls import path
from rest_framework.decorators import api_view

from config.urls import handler404, handler500, urlpatterns
from design_it.core.errors import ApiError


@api_view(["GET"])
def busy(_request):
    raise ApiError(503, "busy", "The server is busy.", headers={"Retry-After": "5"})


@api_view(["GET"])
def crash(_request):
    raise RuntimeError("boom")


urlpatterns = [
    *urlpatterns,
    path("test/busy", busy),
    path("test/crash", crash),
]

__all__ = ["handler404", "handler500", "urlpatterns"]
