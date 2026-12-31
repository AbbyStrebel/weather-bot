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

```bash
docker compose up --build -d
docker compose logs -f
```

Slash commands sync at startup. Global commands can take a few minutes to appear the first time.

## GitHub settings (once)

Settings > Branches > add a rule for `main`:

- Require a pull request before merging
- Require status checks: **CI green**
- Block force pushes

Settings > Code security: enable Dependabot alerts, secret scanning and push protection.
