"""Provider-independent data models. All values are stored in metric units."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class Location(BaseModel):
    name: str
    country: str | None = None
    region: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @property
    def display(self) -> str:
        parts = [self.name, self.region, self.country]
        return ", ".join(p for p in parts if p)


class CurrentWeather(BaseModel):
    temperature_c: float
    feels_like_c: float
    humidity_pct: int
    wind_kmh: float
    weather_code: int


class DailyForecast(BaseModel):
    day: date
    high_c: float
    low_c: float
    precip_probability_pct: int | None = None
    weather_code: int


class Report(BaseModel):
    location: Location
    current: CurrentWeather
    daily: list[DailyForecast]
