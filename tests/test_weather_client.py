import httpx
import pytest

from weather_bot.weather_client import (
    MAX_QUERY_LEN,
    LocationNotFound,
    OpenMeteoClient,
    UpstreamError,
    WeatherError,
    clean_query,
)

GEOCODE_OK = {
    "results": [
        {
            "name": "Portland",
            "admin1": "Oregon",
            "country": "United States",
            "latitude": 45.52,
            "longitude": -122.68,
        }
    ]
}

FORECAST_OK = {
    "current": {
        "temperature_2m": 12.4,
        "apparent_temperature": 10.1,
        "relative_humidity_2m": 80,
        "wind_speed_10m": 14.0,
        "weather_code": 61,
    },
    "daily": {
        "time": ["2026-12-30", "2026-12-31"],
        "temperature_2m_max": [10.0, 8.0],
        "temperature_2m_min": [3.0, 1.0],
        "precipitation_probability_max": [70, None],
        "weather_code": [61, 3],
    },
}


def make_client(handler) -> OpenMeteoClient:
    return OpenMeteoClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def ok_handler(request: httpx.Request) -> httpx.Response:
    if "geocoding" in request.url.host:
        return httpx.Response(200, json=GEOCODE_OK)
    return httpx.Response(200, json=FORECAST_OK)


async def test_get_report_happy_path():
    report = await make_client(ok_handler).get_report("Portland", days=2)
    assert report.location.display == "Portland, Oregon, United States"
    assert report.current.temperature_c == 12.4
    assert len(report.daily) == 2
    assert report.daily[1].precip_probability_pct is None


async def test_days_are_clamped_in_request():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" not in request.url.host:
            seen["days"] = request.url.params["forecast_days"]
        return ok_handler(request)

    await make_client(handler).get_report("Portland", days=99)
    assert seen["days"] == "7"


async def test_unknown_city():
    client = make_client(lambda r: httpx.Response(200, json={"generationtime_ms": 0.1}))
    with pytest.raises(LocationNotFound):
        await client.get_report("Nowhereville")


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_http_errors_become_upstream_error(status):
    client = make_client(lambda r: httpx.Response(status))
    with pytest.raises(UpstreamError):
        await client.get_report("Portland")


async def test_non_json_body():
    client = make_client(lambda r: httpx.Response(200, text="<html>oops</html>"))
    with pytest.raises(UpstreamError):
        await client.get_report("Portland")


async def test_network_failure():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("boom")

    with pytest.raises(UpstreamError):
        await make_client(handler).get_report("Portland")


async def test_malformed_forecast_payload():
    def handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" in request.url.host:
            return httpx.Response(200, json=GEOCODE_OK)
        return httpx.Response(200, json={"current": {}, "daily": {}})

    with pytest.raises(UpstreamError):
        await make_client(handler).get_report("Portland")


async def test_out_of_range_coordinates_rejected():
    bad = {"results": [{"name": "X", "latitude": 999, "longitude": 0}]}
    client = make_client(lambda r: httpx.Response(200, json=bad))
    with pytest.raises(UpstreamError):
        await client.geocode("X")


def test_clean_query_collapses_whitespace():
    assert clean_query("  New   York \n") == "New York"


@pytest.mark.parametrize("bad", ["", "   ", "x" * (MAX_QUERY_LEN + 1)])
def test_clean_query_rejects_bad_input(bad):
    with pytest.raises(WeatherError):
        clean_query(bad)


async def test_query_is_sent_as_param_not_interpolated():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if "geocoding" in request.url.host:
            seen["name"] = request.url.params["name"]
        return ok_handler(request)

    await make_client(handler).geocode("a&b=c/../d")
    assert seen["name"] == "a&b=c/../d"
