"""Discord glue. Keep this file thin: all logic lives in modules that are tested without Discord."""

from __future__ import annotations

import logging
import os

import discord
import httpx
from discord import app_commands

from .formatting import format_current, format_forecast
from .prefs import PrefsStore
from .units import Units
from .weather_client import OpenMeteoClient, WeatherError, WeatherProvider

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
        await self.tree.sync()


def build_bot(provider: WeatherProvider, prefs: PrefsStore) -> WeatherBot:
    bot = WeatherBot(provider, prefs)

    @bot.tree.command(name="weather", description="Current weather for a city")
    @app_commands.describe(city="City name, e.g. Portland")
    @app_commands.checks.cooldown(1, 5.0, key=lambda i: i.user.id)
    async def weather(interaction: discord.Interaction, city: str) -> None:
        await interaction.response.defer(thinking=True)
        try:
            report = await bot.provider.get_report(city, days=1)
        except WeatherError as exc:
            await interaction.followup.send(str(exc))
            return
        await interaction.followup.send(
            format_current(report, bot.prefs.get_units(interaction.user.id))
        )

    @bot.tree.command(name="forecast", description="Multi-day forecast for a city")
    @app_commands.describe(city="City name", days="Number of days (1-7)")
    @app_commands.checks.cooldown(1, 5.0, key=lambda i: i.user.id)
    async def forecast(
        interaction: discord.Interaction,
        city: str,
        days: app_commands.Range[int, 1, 7] = 5,
    ) -> None:
        await interaction.response.defer(thinking=True)
        try:
            report = await bot.provider.get_report(city, days=days)
        except WeatherError as exc:
            await interaction.followup.send(str(exc))
            return
        await interaction.followup.send(
            format_forecast(report, bot.prefs.get_units(interaction.user.id))
        )

    @bot.tree.command(name="units", description="Choose metric or imperial for your results")
    @app_commands.choices(
        system=[
            app_commands.Choice(name="Metric (°C, km/h)", value=Units.METRIC.value),
            app_commands.Choice(name="Imperial (°F, mph)", value=Units.IMPERIAL.value),
        ]
    )
    async def units(interaction: discord.Interaction, system: app_commands.Choice[str]) -> None:
        bot.prefs.set_units(interaction.user.id, Units(system.value))
        await interaction.response.send_message(f"Units set to {system.value}.", ephemeral=True)

    @bot.tree.command(name="forgetme", description="Delete the preferences I store about you")
    async def forgetme(interaction: discord.Interaction) -> None:
        bot.prefs.delete(interaction.user.id)
        await interaction.response.send_message(
            "Your stored preferences are deleted.", ephemeral=True
        )

    @bot.tree.error
    async def on_error(
        interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = f"Slow down, try again in {error.retry_after:.0f}s."
        else:
            log.exception("Unhandled command error", exc_info=error)
            msg = "Something went wrong."
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

    return bot


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN is not set.")
    prefs = PrefsStore(os.environ.get("WEATHER_BOT_DB", "data/prefs.sqlite3"))
    http = httpx.AsyncClient(
        timeout=httpx.Timeout(10.0),
        headers={"User-Agent": "weather-bot (learning project)"},
    )
    bot = build_bot(OpenMeteoClient(http), prefs)
    # log_handler=None: we configured logging above, and the token must never be logged.
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    main()
