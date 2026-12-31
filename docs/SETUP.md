# Setup

## 1. Create the Discord application

1. Go to <https://discord.com/developers/applications> and choose **New Application**.
2. Under **Bot**, choose **Reset Token** and copy it. You see it only once.
3. Leave all **Privileged Gateway Intents** off. The bot uses slash commands only.
4. Under **OAuth2 > URL Generator**, tick scopes `bot` and `applications.commands`. No bot permissions are needed (slash command replies work without any).
5. Open the generated URL and add the bot to a test server.

## 2. Configure

```bash
cp .env.example .env
# edit .env and set DISCORD_TOKEN=...
```

`.env` is git-ignored. Never paste the token into an issue, a commit, or a log.

If the token leaks: **Reset Token** in the developer portal immediately, then update `.env`.

## 3. Run

On Arch you need the Compose plugin: `sudo pacman -S docker-compose docker-buildx`.

```bash
docker compose up --build -d
docker compose logs -f
```

Slash commands sync at startup. Global commands can take a few minutes to appear the first time. `docker compose stop` shuts the bot down cleanly. If it exits repeatedly right after starting, check the token (Compose gives up after 5 failed restarts).

## GitHub settings (once)

Run `scripts/protect-main.sh` once, after the first push and after CI has run once. See [CICD.md](CICD.md) for what it sets. It also turns on Dependabot alerts, secret scanning and push protection.
