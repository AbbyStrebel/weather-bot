"""Open-Meteo client. Takes an injected httpx.AsyncClient so tests need no network."""

from __future__ import annotations

from typing import Protocol

import httpx
from pydantic import ValidationError

from .models import CurrentWeather, DailyForecast, Location, Report

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

MAX_QUERY_LEN = 100
MAX_FORECAST_DAYS = 7


class WeatherError(Exception):
    """Base error. The message is safe to show to Discord users."""


class LocationNotFound(WeatherError):
    pass


class UpstreamError(WeatherError):
    pass


class WeatherProvider(Protocol):
    async def get_report(self, query: str, days: int = 5) -> Report: ...


def clean_query(query: str) -> str:
    """Normalize user input. Rejects empty and oversized strings."""
    cleaned = " ".join(query.split())
    if not cleaned:
        raise WeatherError("Please give me a city name.")
    if len(cleaned) > MAX_QUERY_LEN:
        raise WeatherError("That location name is too long.")
    return cleaned


class OpenMeteoClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def _get_json(self, url: str, params: dict[str, str | int]) -> dict:
        try:
            resp = await self._http.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError("The weather service is unavailable right now.") from exc
        if not isinstance(data, dict):
            raise UpstreamError("The weather service returned an unexpected response.")
        return data

    async def geocode(self, query: str) -> Location:
        query = clean_query(query)
        data = await self._get_json(GEOCODE_URL, {"name": query, "count": 1, "format": "json"})
        results = data.get("results") or []
        if not results:
            raise LocationNotFound(f"I couldn't find a place called “{query}”.")
        r = results[0]
        try:
            return Location(
                name=r["name"],
                country=r.get("country"),
                region=r.get("admin1"),
                latitude=r["latitude"],
                longitude=r["longitude"],
            )
        except (KeyError, ValidationError) as exc:
            raise UpstreamError("The weather service returned an unexpected response.") from exc

    async def get_report(self, query: str, days: int = 5) -> Report:
        days = max(1, min(days, MAX_FORECAST_DAYS))
        location = await self.geocode(query)
        data = await self._get_json(
            FORECAST_URL,
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "wind_speed_10m,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": days,
            },
        )
        try:
            cur = data["current"]
            daily = data["daily"]
            current = CurrentWeather(
                temperature_c=cur["temperature_2m"],
                feels_like_c=cur["apparent_temperature"],
                humidity_pct=cur["relative_humidity_2m"],
                wind_kmh=cur["wind_speed_10m"],
                weather_code=cur["weather_code"],
            )
            forecast = [
                DailyForecast(
                    day=day,
                    high_c=hi,
                    low_c=lo,
                    precip_probability_pct=pp,
                    weather_code=code,
                )
                for day, hi, lo, pp, code in zip(
                    daily["time"],
                    daily["temperature_2m_max"],
                    daily["temperature_2m_min"],
                    daily["precipitation_probability_max"],
                    daily["weather_code"],
                    strict=True,
                )
            ]
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise UpstreamError("The weather service returned an unexpected response.") from exc
        return Report(location=location, current=current, daily=forecast)
