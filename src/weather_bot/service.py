"""Command logic without Discord: turn a request into reply text. Never raises WeatherError."""

from __future__ import annotations

from .formatting import format_current, format_forecast
from .prefs import PrefsStore
from .weather_client import WeatherError, WeatherProvider

DISCORD_MESSAGE_LIMIT = 2000


def _fit(text: str) -> str:
    if len(text) <= DISCORD_MESSAGE_LIMIT:
        return text
    return text[: DISCORD_MESSAGE_LIMIT - 1] + "…"


async def weather_reply(
    provider: WeatherProvider, prefs: PrefsStore, user_id: int, city: str
) -> str:
    try:
        report = await provider.get_report(city, days=1)
    except WeatherError as exc:
        return str(exc)
    return _fit(format_current(report, prefs.get_units(user_id)))


async def forecast_reply(
    provider: WeatherProvider, prefs: PrefsStore, user_id: int, city: str, days: int
) -> str:
    try:
        report = await provider.get_report(city, days=days)
    except WeatherError as exc:
        return str(exc)
    return _fit(format_forecast(report, prefs.get_units(user_id)))
