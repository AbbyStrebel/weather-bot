# Development and testing

## Setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
```

## Daily loop

```bash
ruff check . && ruff format .     # lint, format
pytest                            # tests + coverage report
pip-audit                         # known-vulnerable dependencies
```

CI runs the same commands, so if they pass locally CI should pass.

## Testing approach

Test everything that doesn't need Discord. Only `bot.py` is excluded from coverage.

- **HTTP:** build the client with `httpx.AsyncClient(transport=httpx.MockTransport(handler))`. The handler inspects the request and returns a canned response. See `make_client` in `tests/test_weather_client.py`.
- **Failure paths matter as much as success:** timeouts, 429/5xx, non-JSON, missing fields, out-of-range coordinates, hostile input.
- **Database:** `PrefsStore(":memory:")`, or `tmp_path` for the persistence test.
- **Async:** `pytest-asyncio` runs in auto mode, so write `async def test_...` directly.

### Adding a test for a new field

1. Add the field to the `FORECAST_OK` fixture dict in `tests/test_weather_client.py`.
2. Assert it comes through in `Report`.
3. Add a failure case where the field is missing and expect `UpstreamError`.

## Adding a command

1. Put the logic in a module that doesn't import `discord`, and test it.
2. Add a thin handler in `bot.py` that defers, calls the logic, and sends the result.
3. Add a cooldown if it calls an external service.
4. Update the README command table and check the threat model (docs/threat-model).

## Trying the bot against Discord

See [SETUP.md](SETUP.md). Use a private test server and a separate test bot if you can.

## Workflow

```bash
git switch -c feature/short-name
# edit, test
git push -u origin feature/short-name
gh pr create --fill
```

CI runs on the PR. Merge (squash) when `CI green` passes. Details in [CICD.md](CICD.md).
