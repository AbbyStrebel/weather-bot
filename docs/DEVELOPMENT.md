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
pip-audit -r requirements.txt      # known-vulnerable dependencies in the lockfile
```

CI runs the same commands, so if they pass locally CI should pass.

## Testing approach

Test everything that doesn't need Discord. Coverage is enforced at 90% (`fail_under`), and `bot.py` is included. Its command callbacks are called directly with `MagicMock` interactions (see `tests/test_bot_glue.py`). That checks our logic (defer first, errors become replies, prefs are saved), but not Discord's behavior. Do a real run on a test server before releasing.

- **HTTP:** build the client with `httpx.AsyncClient(transport=httpx.MockTransport(handler))`. The handler inspects the request and returns a canned response. See `make_client` in `tests/test_weather_client.py`.
- **Failure paths matter as much as success:** timeouts, 429/5xx, non-JSON, missing fields, out-of-range coordinates, hostile input.
- **Database:** `PrefsStore(":memory:")`, or `tmp_path` for the persistence test.
- **Async:** `pytest-asyncio` runs in auto mode, so write `async def test_...` directly.

### Adding a test for a new field

1. Add the field to the `FORECAST_OK` fixture dict in `tests/test_weather_client.py`.
2. Assert it comes through in `Report`.
3. Add a failure case where the field is missing and expect `UpstreamError`.

## Changing dependencies

`requirements.txt` is a hash-locked file used by the Docker image. Regenerate it with the same Python as the image, so environment markers match:

```bash
docker run --rm -v "$PWD":/w -w /w python:3.12-slim sh -c \
  'pip install -q pip-tools && pip-compile --generate-hashes --strip-extras -o requirements.txt pyproject.toml'
```

Dependabot also opens PRs for it. Review them; don't auto-merge (threat T2).

## Adding a command

1. Put the logic in a module that doesn't import `discord`, and test it.
2. Add a thin handler in `bot.py` that defers, calls the logic, and sends the result.
3. Add a cooldown. Every command has one (threat T4).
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
