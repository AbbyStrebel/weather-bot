"""Discord glue. Keep this file thin: logic lives in modules that are tested without Discord."""

from __future__ import annotations

import asyncio
import logging
import math
import os
import signal

import discord
import httpx
from discord import app_commands

from .cache import CachedProvider
from .prefs import PrefsStore
from .service import forecast_reply, weather_reply
from .units import Units
from .weather_client import MAX_QUERY_LEN, OpenMeteoClient, WeatherProvider

log = logging.getLogger("weather_bot")


class WeatherBot(discord.Client):
    def __init__(self, provider: WeatherProvider, prefs: PrefsStore) -> None:
        # Slash commands only: no privileged intents (no message content, members or presence).
        super().__init__(
            intents=discord.Intents.none(),
            allowed_mentions=discord.AllowedMentions.none(),
        )
        self.provider = provider
        self.prefs = prefs
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        # A failed sync should not stop the bot from starting; existing commands keep working.
        try:
            await self.tree.sync()
        except discord.HTTPException:
            log.exception("Command sync failed; continuing with previously registered commands")


def build_bot(provider: WeatherProvider, prefs: PrefsStore) -> WeatherBot:
    bot = WeatherBot(provider, prefs)

    @bot.tree.command(name="weather", description="Current weather for a city")
    @app_commands.describe(city="City name, e.g. Portland")
    @app_commands.checks.cooldown(1, 5.0)
    async def weather(
        interaction: discord.Interaction, city: app_commands.Range[str, 1, MAX_QUERY_LEN]
    ) -> None:
        log.info("command=weather")
        await interaction.response.defer(thinking=True)
        text = await weather_reply(bot.provider, bot.prefs, interaction.user.id, city)
        await interaction.followup.send(text)

    @bot.tree.command(name="forecast", description="Multi-day forecast for a city")
    @app_commands.describe(city="City name", days="Number of days (1-7)")
    @app_commands.checks.cooldown(1, 5.0)
    async def forecast(
        interaction: discord.Interaction,
        city: app_commands.Range[str, 1, MAX_QUERY_LEN],
        days: app_commands.Range[int, 1, 7] = 5,
    ) -> None:
        log.info("command=forecast")
        await interaction.response.defer(thinking=True)
        text = await forecast_reply(bot.provider, bot.prefs, interaction.user.id, city, days)
        await interaction.followup.send(text)

    @bot.tree.command(name="units", description="Choose metric or imperial for your results")
    @app_commands.choices(
        system=[
            app_commands.Choice(name="Metric (°C, km/h)", value=Units.METRIC.value),
            app_commands.Choice(name="Imperial (°F, mph)", value=Units.IMPERIAL.value),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0)
    async def units(interaction: discord.Interaction, system: app_commands.Choice[str]) -> None:
        log.info("command=units")
        bot.prefs.set_units(interaction.user.id, Units(system.value))
        await interaction.response.send_message(f"Units set to {system.value}.", ephemeral=True)

    @bot.tree.command(name="forgetme", description="Delete the preferences I store about you")
    @app_commands.checks.cooldown(1, 3.0)
    async def forgetme(interaction: discord.Interaction) -> None:
        log.info("command=forgetme")
        bot.prefs.delete(interaction.user.id)
        await interaction.response.send_message(
            "Your stored preferences are deleted.", ephemeral=True
        )

    @bot.tree.error
    async def on_error(
        interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = f"Slow down, try again in {max(1, math.ceil(error.retry_after))}s."
        else:
            log.error("Unhandled command error", exc_info=error)
            msg = "Something went wrong."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.HTTPException:
            # The interaction expired or was already answered; nothing more we can do.
            log.warning("Could not deliver error reply")

    return bot


async def _run(token: str) -> None:  # pragma: no cover - needs a live Discord connection
    prefs = PrefsStore(os.environ.get("WEATHER_BOT_DB", "data/prefs.sqlite3"))
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(10.0),
            limits=httpx.Limits(max_connections=10),
            headers={"User-Agent": "weather-bot (learning project)"},
        ) as http:
            bot = build_bot(CachedProvider(OpenMeteoClient(http)), prefs)
            stop_tasks: set[asyncio.Task[None]] = set()

            def request_stop() -> None:
                task = asyncio.get_running_loop().create_task(bot.close())
                stop_tasks.add(task)
                task.add_done_callback(stop_tasks.discard)

            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(sig, request_stop)
            async with bot:
                await bot.start(token)
    finally:
        prefs.close()


def main() -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    # httpx logs full request URLs at INFO, which would put users' city searches in the logs.
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN is not set.")
    asyncio.run(_run(token))


if __name__ == "__main__":  # pragma: no cover
    main()
