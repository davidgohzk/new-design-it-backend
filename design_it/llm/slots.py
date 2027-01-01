"""Caps concurrent upstream calls. Past the cap a call waits its turn: an assessment makes several, and
refusing one halfway would waste the rest.
"""

import asyncio
from weakref import WeakKeyDictionary

from django.conf import settings

# A semaphore belongs to one event loop. The server has one loop; each test has its own.
_slots: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()


def upstream_slot() -> asyncio.Semaphore:
    """Use as `async with upstream_slot():` around one upstream call."""
    return _slots.setdefault(asyncio.get_running_loop(), asyncio.Semaphore(settings.MAX_CONCURRENT_UPSTREAM))
