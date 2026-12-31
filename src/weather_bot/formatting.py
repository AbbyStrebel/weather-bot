"""Turn a Report into plain text. Pure, so it is testable without Discord."""

from __future__ import annotations

from .models import Report
from .units import Units, describe, speed, temperature


def format_current(report: Report, units: Units) -> str:
    c = report.current
    return (
        f"**{report.location.display}**\n"
        f"{describe(c.weather_code)}, {temperature(c.temperature_c, units)} "
        f"(feels like {temperature(c.feels_like_c, units)})\n"
        f"Humidity {c.humidity_pct}%, wind {speed(c.wind_kmh, units)}"
    )


def format_forecast(report: Report, units: Units) -> str:
    lines = [f"**{report.location.display}**"]
    for d in report.daily:
        rain = f", {d.precip_probability_pct}% rain" if d.precip_probability_pct is not None else ""
        lines.append(
            f"{d.day:%a %d %b}: {describe(d.weather_code)}, "
            f"{temperature(d.high_c, units)} / {temperature(d.low_c, units)}{rain}"
        )
    return "\n".join(lines)
