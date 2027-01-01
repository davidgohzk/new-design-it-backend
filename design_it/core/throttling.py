"""Sliding-window request limits per client IP, kept in the in-memory cache (they reset on restart).

The rates are read per request rather than from DRF's THROTTLE_RATES, which DRF freezes at import.
"""

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class _PerIpThrottle(SimpleRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class PerMinuteThrottle(_PerIpThrottle):
    scope = "minute"

    def get_rate(self):
        return f"{settings.RATE_LIMIT_PER_MINUTE}/min"


class PerDayThrottle(_PerIpThrottle):
    scope = "day"

    def get_rate(self):
        return f"{settings.RATE_LIMIT_PER_DAY}/day"
