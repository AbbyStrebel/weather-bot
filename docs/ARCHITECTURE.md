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
| `cache.py` | `CachedProvider`: 10-minute TTL cache around any provider. Never caches errors. | no | `test_cache_and_service.py` |
| `service.py` | `weather_reply` / `forecast_reply`: provider + prefs to reply text. Turns `WeatherError` into a message and truncates to 2000 chars. | no | same |
| `bot.py` | Slash commands, cooldowns, error replies, startup and clean shutdown. Calls the modules above. | **yes** | `test_bot_glue.py` (callbacks called directly with fake interactions) |

## Request flow: `/weather Portland`

1. Discord sends an interaction to the bot over the gateway websocket.
2. `bot.py` defers the reply (Discord requires an answer within 3 seconds) and calls `weather_reply(...)`.
3. `CachedProvider` returns a cached report if one is under 10 minutes old. Otherwise `OpenMeteoClient` cleans the query, calls the geocoding endpoint, then the forecast endpoint (at most 5 upstream calls in flight at once). Each response is read with a 256 KiB cap and validated.
4. `weather_reply` reads the user's units from `PrefsStore` and returns `format_current(report, units)`, which `bot.py` sends as the followup.

Errors: any failure inside the client becomes a `WeatherError` with a fixed message that is safe to show to users and never echoes user input. Raw exceptions are never sent to Discord. Failures are logged with the HTTP status or exception type only, never the URL or query.

Shutdown: `main()` runs the bot with `asyncio.run`. SIGTERM and SIGINT call `bot.close()`, and the HTTP client and database are closed on the way out. Compose runs with `init: true`.

## Design decisions

- **Always fetch metric, convert on output.** One cached shape (so the cache is shared by users with different units), and unit logic is a pure function that is easy to test.
- **Inject the HTTP client.** Tests pass `httpx.MockTransport`, so there are no network calls and no mocking library.
- **`WeatherProvider` protocol.** To switch to OpenWeatherMap, write a class with `get_report()` returning a `Report`. Nothing else changes.
- **No privileged intents, no message content.** Slash commands only, which also shrinks the attack surface.
- **SQLite via stdlib.** One tiny table, no ORM.
- **Metric is the default** until a user runs `/units`.

## Data stored

| Data | Where | Retention |
|---|---|---|
| Discord user ID, unit choice | SQLite at `WEATHER_BOT_DB` (Docker volume `/data`), `secure_delete` on | Until `/forgetme` |
| Recent city queries and reports | In process memory only (cache), max 256 entries | 10 minutes or until restart |

City queries are sent to Open-Meteo. The bot does not write them to disk or logs (httpx request logging is turned down on purpose).

## Known limits

- SQLite calls are synchronous on the event loop. Fine for one small table on a local volume. Move to `asyncio.to_thread` if traffic grows.
- Command sync (`tree.sync()`) runs at every start. A failure is logged and the bot keeps its previously registered commands.
- Replies are public. Discord does not let a deferred public reply turn private afterwards.
