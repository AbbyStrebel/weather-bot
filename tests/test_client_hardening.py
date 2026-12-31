"""Edge cases and failure paths for the Open-Meteo client."""

import copy
import logging

import httpx
import pytest

from tests.test_weather_client import FORECAST_OK, GEOCODE_OK, make_client, ok_handler
from weather_bot.weather_client import (
    MAX_RESPONSE_BYTES,
    LocationNotFound,
    UpstreamError,
)


def handler_with(forecast=None, geocode=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" in request.url.host:
            return httpx.Response(200, json=GEOCODE_OK if geocode is None else geocode)
        return httpx.Response(200, json=FORECAST_OK if forecast is None else forecast)

    return handler


@pytest.mark.parametrize("body", [[], None, "text", 5])
async def test_non_object_json_is_upstream_error(body):
    client = make_client(lambda r: httpx.Response(200, json=body))
    with pytest.raises(UpstreamError):
        await client.geocode("Portland")


@pytest.mark.parametrize(
    "geocode",
    [
        {"results": {"name": "x"}},
        {"results": ["not a dict"]},
        {"results": [{"latitude": 1, "longitude": 1}]},  # missing name
        {"results": [{"name": "x" * 500, "latitude": 1, "longitude": 1}]},  # name too long
    ],
)
async def test_malformed_geocode_results(geocode):
    client = make_client(handler_with(geocode=geocode))
    with pytest.raises(UpstreamError):
        await client.geocode("Portland")


async def test_mismatched_daily_array_lengths():
    bad = copy.deepcopy(FORECAST_OK)
    bad["daily"]["temperature_2m_max"] = [10.0]  # shorter than "time"
    with pytest.raises(UpstreamError):
        await make_client(handler_with(forecast=bad)).get_report("Portland", days=2)


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("current", "temperature_2m", None),
        ("current", "relative_humidity_2m", 250),
        ("current", "weather_code", 999),
        ("current", "wind_speed_10m", -5),
        ("daily", "precipitation_probability_max", [500, 10]),
    ],
)
async def test_out_of_range_or_null_forecast_values(section, key, value):
    bad = copy.deepcopy(FORECAST_OK)
    bad[section][key] = value
    with pytest.raises(UpstreamError):
        await make_client(handler_with(forecast=bad)).get_report("Portland", days=2)


@pytest.mark.parametrize("days", [0, -3])
async def test_days_below_one_are_clamped_up(days):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" not in request.url.host:
            seen["days"] = request.url.params["forecast_days"]
        return ok_handler(request)

    await make_client(handler).get_report("Portland", days=days)
    assert seen["days"] == "1"


@pytest.mark.parametrize("status", [400, 404])
async def test_other_4xx_are_upstream_errors(status):
    with pytest.raises(UpstreamError):
        await make_client(lambda r: httpx.Response(status)).geocode("Portland")


async def test_forecast_call_failure_after_good_geocode():
    def handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" in request.url.host:
            return httpx.Response(200, json=GEOCODE_OK)
        return httpx.Response(503)

    with pytest.raises(UpstreamError):
        await make_client(handler).get_report("Portland")


async def test_oversized_response_is_rejected():
    big = b"{" + b" " * (MAX_RESPONSE_BYTES + 10) + b"}"
    client = make_client(lambda r: httpx.Response(200, content=big))
    with pytest.raises(UpstreamError):
        await client.geocode("Portland")


async def test_not_found_message_does_not_echo_input():
    client = make_client(lambda r: httpx.Response(200, json={}))
    with pytest.raises(LocationNotFound) as info:
        await client.geocode("[click](http://evil.example) @everyone")
    assert "evil" not in str(info.value)
    assert "@everyone" not in str(info.value)


async def test_failures_are_logged_without_user_input(caplog):
    caplog.set_level(logging.WARNING)
    client = make_client(lambda r: httpx.Response(429))
    with pytest.raises(UpstreamError):
        await client.geocode("secret-city-name")
    assert "429" in caplog.text
    assert "secret-city-name" not in caplog.text
