"""A small TTL cache that wraps any WeatherProvider. Errors are never cached."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable

from .models import Report
from .weather_client import MAX_FORECAST_DAYS, WeatherProvider, clean_query


class CachedProvider:
    def __init__(
        self,
        inner: WeatherProvider,
        ttl_seconds: float = 600.0,
        max_entries: int = 256,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inner = inner
        self._ttl = ttl_seconds
        self._max = max_entries
        self._clock = clock
        self._items: OrderedDict[tuple[str, int], tuple[float, Report]] = OrderedDict()

    async def get_report(self, query: str, days: int = 5) -> Report:
        days = max(1, min(days, MAX_FORECAST_DAYS))
        key = (clean_query(query).casefold(), days)
        now = self._clock()
        hit = self._items.get(key)
        if hit and now - hit[0] < self._ttl:
            self._items.move_to_end(key)
            return hit[1]
        report = await self._inner.get_report(query, days)
        self._items[key] = (now, report)
        self._items.move_to_end(key)
        while len(self._items) > self._max:
            self._items.popitem(last=False)
        return report
