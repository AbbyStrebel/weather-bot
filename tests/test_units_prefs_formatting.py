from datetime import date

import pytest

from weather_bot.formatting import format_current, format_forecast
from weather_bot.models import CurrentWeather, DailyForecast, Location, Report
from weather_bot.prefs import PrefsStore
from weather_bot.units import Units, describe, speed, temperature


def test_temperature_conversion():
    assert temperature(0, Units.METRIC) == "0°C"
    assert temperature(0, Units.IMPERIAL) == "32°F"
    assert temperature(100, Units.IMPERIAL) == "212°F"


def test_speed_conversion():
    assert speed(100, Units.METRIC) == "100 km/h"
    assert speed(100, Units.IMPERIAL) == "62 mph"


def test_describe_known_and_unknown():
    assert describe(0) == "Clear sky"
    assert describe(12345) == "Unknown conditions"


@pytest.fixture
def report() -> Report:
    return Report(
        location=Location(
            name="Portland", region="Oregon", country="US", latitude=45, longitude=-122
        ),
        current=CurrentWeather(
            temperature_c=10, feels_like_c=8, humidity_pct=70, wind_kmh=20, weather_code=3
        ),
        daily=[
            DailyForecast(
                day=date(2026, 12, 30),
                high_c=10,
                low_c=2,
                precip_probability_pct=40,
                weather_code=61,
            ),
            DailyForecast(day=date(2026, 12, 31), high_c=9, low_c=1, weather_code=0),
        ],
    )


def test_format_current_metric_and_imperial(report):
    assert "10°C" in format_current(report, Units.METRIC)
    out = format_current(report, Units.IMPERIAL)
    assert "50°F" in out and "12 mph" in out


def test_format_forecast_handles_missing_precip(report):
    out = format_forecast(report, Units.METRIC)
    assert "40% rain" in out
    assert out.splitlines()[-1].count("rain") == 0


def test_prefs_default_set_update_delete():
    store = PrefsStore(":memory:")
    assert store.get_units(1) is Units.METRIC
    store.set_units(1, Units.IMPERIAL)
    assert store.get_units(1) is Units.IMPERIAL
    store.set_units(1, Units.METRIC)
    assert store.get_units(1) is Units.METRIC
    store.set_units(2, Units.IMPERIAL)
    store.delete(1)
    assert store.get_units(1) is Units.METRIC
    assert store.get_units(2) is Units.IMPERIAL
    store.close()


def test_prefs_persist_to_disk(tmp_path):
    path = tmp_path / "nested" / "prefs.sqlite3"
    a = PrefsStore(path)
    a.set_units(7, Units.IMPERIAL)
    a.close()
    b = PrefsStore(path)
    assert b.get_units(7) is Units.IMPERIAL
    b.close()


def test_no_negative_zero():
    assert temperature(-0.4, Units.METRIC) == "0°C"
    assert temperature(-17.9, Units.IMPERIAL) == "0°F"
    assert speed(0.3, Units.METRIC) == "0 km/h"


def test_secure_delete_is_enabled(tmp_path):
    # PRAGMA secure_delete makes SQLite overwrite deleted rows, so /forgetme leaves no residue.
    for path in (":memory:", tmp_path / "p.sqlite3"):
        store = PrefsStore(path)
        assert store._db.execute("PRAGMA secure_delete").fetchone()[0] == 1
        store.close()
