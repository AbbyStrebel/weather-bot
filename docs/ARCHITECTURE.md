# Architecture

## Goal

Keep the Discord part so thin that nearly everything can be tested with plain `pytest`: no bot token, no network, no Discord.

## Modules

| Module | Responsibility | Imports `discord`? | Tested by |
|---|---|---|---|
| `models.py` | Pydantic models (`Location`, `CurrentWeather`, `DailyForecast`, `Report`). All values metric. Validates ranges. | no | indirectly |
| `weather_client.py` | `OpenMeteoClient`: geocode a city, fetch forecast, validate and map the response, raise `WeatherError` subclasses. | no | `test_weather_client.py` |
| `units.py` | °C/°F and km/h/mph conversion, WMO weather code names. | no | `test_units_prefs_formatting.py` |
| `formatting.py` | `Report` + `Units` to message text. | no | same |
| `prefs.py` | SQLite store: Discord user ID to unit choice. | no | same |
| `bot.py` | Slash commands, cooldowns, error replies. Calls the modules above. | **yes** | manual (excluded from coverage) |

## Request flow: `/weather Portland`

1. Discord sends an interaction to the bot over the gateway websocket.
2. `bot.py` defers the reply (Discord requires an answer within 3 seconds) and calls `provider.get_report("Portland", days=1)`.
3. `OpenMeteoClient` cleans the query, calls the geocoding endpoint, then the forecast endpoint. Responses are validated into models.
4. `bot.py` reads the user's units from `PrefsStore` and sends `format_current(report, units)`.

Errors: any failure inside the client becomes a `WeatherError` with a message that is safe to show to users. Raw exceptions are never sent to Discord.

## Design decisions

- **Always fetch metric, convert on output.** One cached shape, and unit logic is a pure function that is easy to test.
- **Inject the HTTP client.** Tests pass `httpx.MockTransport`, so there are no network calls and no mocking library.
- **`WeatherProvider` protocol.** To switch to OpenWeatherMap, write a class with `get_report()` returning a `Report`. Nothing else changes.
- **No privileged intents, no message content.** Slash commands only, which also shrinks the attack surface.
- **SQLite via stdlib.** One tiny table, no ORM.
- **Metric is the default** until a user runs `/units`.

## Data stored

| Data | Where | Retention |
|---|---|---|
| Discord user ID, unit choice | SQLite at `WEATHER_BOT_DB` (Docker volume `/data`) | Until `/forgetme` |

City queries are sent to Open-Meteo and not stored by the bot.
