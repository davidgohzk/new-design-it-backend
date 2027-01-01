"""Liveness and reachability. Nothing here asks the model for a completion.

/health is what the browser pings on load to wake a sleeping free-tier host.
"""

import logging
import time

import httpx2
from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

logger = logging.getLogger("design_it.health")


@extend_schema(exclude=True)
@api_view(["GET"])
@throttle_classes([])
def root(_request):
    return Response({"service": "design-it-backend", "status": "ok"})


@extend_schema(exclude=True)
@api_view(["GET", "HEAD"])
@throttle_classes([])
def health(_request):
    return Response({"status": "ok"})


@extend_schema(exclude=True)
@api_view(["GET"])
def upstream(_request):
    """Checks this host can reach SoCLaaS at all. Any HTTP status proves the network path works."""
    headers = {"Authorization": f"Bearer {settings.SOCLAAS_API_KEY}"} if settings.SOCLAAS_API_KEY else {}
    started = time.perf_counter()
    try:
        with httpx2.Client(timeout=10.0) as http:
            response = http.get(f"{settings.SOCLAAS_BASE_URL}/models", headers=headers)
    except httpx2.HTTPError as exc:
        # The one endpoint whose job is diagnosing a network failure, so the reason is logged.
        logger.warning("Upstream health check failed: %s: %s", type(exc).__name__, exc)
        return Response({"reachable": False, "status": None, "latency_ms": _elapsed_ms(started)})
    return Response({"reachable": True, "status": response.status_code, "latency_ms": _elapsed_ms(started)})


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
