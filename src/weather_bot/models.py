"""Provider-independent data models. All values are stored in metric units.

Fields are bounded so a bad or hostile upstream cannot push absurd values into messages.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class Location(BaseModel):
    name: str = Field(max_length=100)
    country: str | None = Field(default=None, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @property
    def display(self) -> str:
        parts = [self.name, self.region, self.country]
        return ", ".join(p for p in parts if p)


class CurrentWeather(BaseModel):
    temperature_c: float = Field(ge=-100, le=70)
    feels_like_c: float = Field(ge=-150, le=100)
    humidity_pct: int = Field(ge=0, le=100)
    wind_kmh: float = Field(ge=0, le=500)
    weather_code: int = Field(ge=0, le=99)


class DailyForecast(BaseModel):
    day: date
    high_c: float = Field(ge=-100, le=70)
    low_c: float = Field(ge=-100, le=70)
    precip_probability_pct: int | None = Field(default=None, ge=0, le=100)
    weather_code: int = Field(ge=0, le=99)


class Report(BaseModel):
    location: Location
    current: CurrentWeather
    daily: list[DailyForecast] = Field(max_length=16)
