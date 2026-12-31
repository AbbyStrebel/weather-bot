"""Unit conversion and display helpers. Pure functions, no I/O."""

from __future__ import annotations

from enum import StrEnum


class Units(StrEnum):
    METRIC = "metric"
    IMPERIAL = "imperial"


def temperature(celsius: float, units: Units) -> str:
    # round() returns an int, so we never print "-0".
    if units is Units.IMPERIAL:
        return f"{round(celsius * 9 / 5 + 32)}°F"
    return f"{round(celsius)}°C"


def speed(kmh: float, units: Units) -> str:
    if units is Units.IMPERIAL:
        return f"{round(kmh * 0.621371)} mph"
    return f"{round(kmh)} km/h"


# WMO weather interpretation codes, as used by Open-Meteo.
_WMO = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    56: "Freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    66: "Freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light showers",
    81: "Showers",
    82: "Violent showers",
    85: "Snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with heavy hail",
}


def describe(code: int) -> str:
    return _WMO.get(code, "Unknown conditions")
