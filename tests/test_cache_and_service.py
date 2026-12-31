from datetime import date

import pytest

from weather_bot.cache import CachedProvider
from weather_bot.models import CurrentWeather, DailyForecast, Location, Report
from weather_bot.prefs import PrefsStore
from weather_bot.service import DISCORD_MESSAGE_LIMIT, forecast_reply, weather_reply
from weather_bot.units import Units
from weather_bot.weather_client import LocationNotFound, UpstreamError, WeatherError


def make_report(name: str = "Portland") -> Report:
    return Report(
        location=Location(name=name, latitude=1, longitude=1),
        current=CurrentWeather(
            temperature_c=10, feels_like_c=9, humidity_pct=50, wind_kmh=10, weather_code=0
        ),
        daily=[DailyForecast(day=date(2026, 12, 30), high_c=10, low_c=0, weather_code=0)],
    )


class FakeProvider:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, int]] = []
        self.error = error

    async def get_report(self, query: str, days: int = 5) -> Report:
        self.calls.append((query, days))
        if self.error:
            raise self.error
        return make_report(query)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def prefs():
    store = PrefsStore(":memory:")
    yield store
    store.close()


# --- cache ---------------------------------------------------------------------------------


async def test_cache_hits_within_ttl_and_normalizes_key():
    inner, clock = FakeProvider(), Clock()
    cache = CachedProvider(inner, ttl_seconds=60, clock=clock)
    await cache.get_report("New  York", 3)
    clock.now = 59
    await cache.get_report(" new york ", 3)
    assert len(inner.calls) == 1


async def test_cache_expires_after_ttl():
    inner, clock = FakeProvider(), Clock()
    cache = CachedProvider(inner, ttl_seconds=60, clock=clock)
    await cache.get_report("Paris", 1)
    clock.now = 61
    await cache.get_report("Paris", 1)
    assert len(inner.calls) == 2


async def test_cache_key_includes_days():
    inner = FakeProvider()
    cache = CachedProvider(inner)
    await cache.get_report("Paris", 1)
    await cache.get_report("Paris", 5)
    assert len(inner.calls) == 2


async def test_cache_evicts_oldest_when_full():
    inner = FakeProvider()
    cache = CachedProvider(inner, max_entries=2)
    for city in ("a", "b", "c"):
        await cache.get_report(city, 1)
    await cache.get_report("a", 1)  # was evicted, so this is a miss
    assert len(inner.calls) == 4


async def test_cache_does_not_store_errors():
    inner = FakeProvider(error=UpstreamError("down"))
    cache = CachedProvider(inner)
    for _ in range(2):
        with pytest.raises(UpstreamError):
            await cache.get_report("Paris", 1)
    assert len(inner.calls) == 2


async def test_cache_rejects_bad_query_before_calling_inner():
    inner = FakeProvider()
    with pytest.raises(WeatherError):
        await CachedProvider(inner).get_report("   ", 1)
    assert inner.calls == []


# --- service -------------------------------------------------------------------------------


async def test_weather_reply_uses_user_units(prefs):
    prefs.set_units(5, Units.IMPERIAL)
    text = await weather_reply(FakeProvider(), prefs, 5, "Portland")
    assert "50°F" in text
    assert "10°C" in await weather_reply(FakeProvider(), prefs, 6, "Portland")


async def test_weather_reply_turns_errors_into_text(prefs):
    err = LocationNotFound("I couldn't find that location.")
    assert await weather_reply(FakeProvider(error=err), prefs, 1, "x") == str(err)


async def test_forecast_reply_passes_days(prefs):
    provider = FakeProvider()
    await forecast_reply(provider, prefs, 1, "Paris", 4)
    assert provider.calls == [("Paris", 4)]


async def test_forecast_reply_turns_errors_into_text(prefs):
    err = UpstreamError("down")
    assert await forecast_reply(FakeProvider(error=err), prefs, 1, "x", 3) == "down"


async def test_reply_is_truncated_to_discord_limit(prefs):
    long_name = "x" * (DISCORD_MESSAGE_LIMIT + 50)

    class LongProvider(FakeProvider):
        async def get_report(self, query, days=5):
            report = make_report()
            object.__setattr__(report.location, "name", long_name)  # bypass validation on purpose
            return report

    text = await weather_reply(LongProvider(), prefs, 1, "x")
    assert len(text) == DISCORD_MESSAGE_LIMIT
    assert text.endswith("…")
