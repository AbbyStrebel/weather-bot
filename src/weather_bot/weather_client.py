"""Open-Meteo client. Takes an injected httpx.AsyncClient so tests need no network."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError

from .models import CurrentWeather, DailyForecast, Location, Report

log = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

MAX_QUERY_LEN = 100
MAX_FORECAST_DAYS = 7
MAX_RESPONSE_BYTES = 256 * 1024
MAX_CONCURRENT_REQUESTS = 5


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


# Raw Open-Meteo payload shapes. Validating these in one place replaces ad hoc dict indexing.
class _GeoResult(BaseModel):
    name: str
    latitude: float
    longitude: float
    country: str | None = None
    admin1: str | None = None


class _GeoResponse(BaseModel):
    results: list[_GeoResult] = []


class _Current(BaseModel):
    temperature_2m: float
    apparent_temperature: float
    relative_humidity_2m: int
    wind_speed_10m: float
    weather_code: int


class _Daily(BaseModel):
    time: list[date]
    temperature_2m_max: list[float]
    temperature_2m_min: list[float]
    precipitation_probability_max: list[int | None]
    weather_code: list[int]


class _ForecastResponse(BaseModel):
    current: _Current
    daily: _Daily


_UNEXPECTED = "The weather service returned an unexpected response."


class OpenMeteoClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http
        # Global cap on in-flight upstream calls, regardless of how many users ask at once.
        self._slots = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    async def _get_json(self, url: str, params: dict[str, str | int | float]) -> object:
        """GET with a hard cap on response size. Never logs the URL or query (user input)."""
        try:
            async with self._slots, self._http.stream("GET", url, params=params) as resp:
                resp.raise_for_status()
                body = bytearray()
                async for chunk in resp.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        log.warning("open-meteo response too large")
                        raise UpstreamError(_UNEXPECTED)
            return json.loads(body)
        except httpx.HTTPStatusError as exc:
            log.warning("open-meteo HTTP %s", exc.response.status_code)
            raise UpstreamError("The weather service is unavailable right now.") from exc
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("open-meteo request failed: %s", type(exc).__name__)
            raise UpstreamError("The weather service is unavailable right now.") from exc

    async def geocode(self, query: str) -> Location:
        query = clean_query(query)
        data = await self._get_json(GEOCODE_URL, {"name": query, "count": 1, "format": "json"})
        try:
            parsed = _GeoResponse.model_validate(data)
            if not parsed.results:
                raise LocationNotFound("I couldn't find that location.")
            r = parsed.results[0]
            return Location(
                name=r.name,
                country=r.country,
                region=r.admin1,
                latitude=r.latitude,
                longitude=r.longitude,
            )
        except ValidationError as exc:
            log.warning("open-meteo geocode payload rejected")
            raise UpstreamError(_UNEXPECTED) from exc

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
            raw = _ForecastResponse.model_validate(data)
            c, d = raw.current, raw.daily
            current = CurrentWeather(
                temperature_c=c.temperature_2m,
                feels_like_c=c.apparent_temperature,
                humidity_pct=c.relative_humidity_2m,
                wind_kmh=c.wind_speed_10m,
                weather_code=c.weather_code,
            )
            forecast = [
                DailyForecast(
                    day=day, high_c=hi, low_c=lo, precip_probability_pct=pp, weather_code=code
                )
                for day, hi, lo, pp, code in zip(
                    d.time,
                    d.temperature_2m_max,
                    d.temperature_2m_min,
                    d.precipitation_probability_max,
                    d.weather_code,
                    strict=True,
                )
            ]
            return Report(location=location, current=current, daily=forecast)
        except (ValidationError, ValueError) as exc:
            log.warning("open-meteo forecast payload rejected")
            raise UpstreamError(_UNEXPECTED) from exc
