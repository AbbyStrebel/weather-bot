# weather-bot

[![CI](https://github.com/AbbyStrebel/weather-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/AbbyStrebel/weather-bot/actions/workflows/ci.yml)

A small Discord weather bot in Python. It is a learning project for three things: building a bot, testing as much as possible **without Discord**, and practicing CI/CD with a threat model.

## Docs

| | |
|---|---|
| [Setup](docs/SETUP.md) | Discord app, token, Docker |
| [Architecture](docs/ARCHITECTURE.md) | How it is built and why |
| [Development](docs/DEVELOPMENT.md) | Testing approach and workflow |
| [CI/CD](docs/CICD.md) | Pipelines and branch protection |
| [**Threat model**](docs/threat-model/THREAT_MODEL.md) | STRIDE analysis, plus a [Threat Dragon file](docs/threat-model/weather-bot.threatdragon.json) |

## Commands

| Command | What it does |
|---|---|
| `/weather city` | Current conditions |
| `/forecast city [days]` | 1 to 7 day forecast (default 5) |
| `/units metric\|imperial` | Your personal unit preference (private reply) |
| `/forgetme` | Delete the data the bot stores about you |

Weather data comes from [Open-Meteo](https://open-meteo.com/) (no API key). The bot stores only your Discord user ID and unit choice.

## How it is organized

```
src/weather_bot/
  models.py          pydantic models, always metric
  weather_client.py  Open-Meteo client (httpx client is injected)
  cache.py           10-minute TTL cache around any provider
  service.py         provider + prefs -> reply text (no Discord)
  units.py           conversions and WMO weather-code names
  formatting.py      Report -> text
  prefs.py           SQLite per-user unit preference
  bot.py             Discord glue only, intentionally thin
tests/               no network, no Discord; bot.py callbacks tested with fake interactions
requirements.txt     hash-locked dependencies used by the Docker image
docs/                setup guide and threat model
```

The rule: **logic goes in modules that do not import `discord`**. `bot.py` only maps slash commands onto them.

## Develop

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
ruff check . && ruff format --check .
pytest
pip-audit -r requirements.txt
```

## Run it

See [docs/SETUP.md](docs/SETUP.md) for creating the Discord application. Then:

```bash
cp .env.example .env     # put your token in .env
docker compose up --build -d
docker compose logs -f
```

## CI/CD

| Workflow | Checks |
|---|---|
| `ci.yml` | ruff, pytest (3.12, 3.13, 3.14, 90% coverage minimum), pip-audit, gitleaks, Docker build + non-root smoke test + Trivy. A final `CI green` job is the single branch-protection check. |
| `codeql.yml` | CodeQL static analysis, weekly and on PRs. |
| `dependabot.yml` | Weekly updates for pip, Actions and Docker. |

All actions are pinned by commit SHA and workflows default to `contents: read`.

## Security

The threat model lives in [docs/threat-model/](docs/threat-model/THREAT_MODEL.md). Open the `.threatdragon.json` file at [threatdragon.com](https://threatdragon.com) to see the diagram. Update it whenever you add a data store, an inbound interface, or a new secret.
