"""Smoke tests for bot.py. Callbacks are invoked directly with fake interactions, no Discord."""

from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord import app_commands

from tests.test_cache_and_service import FakeProvider
from weather_bot.bot import build_bot
from weather_bot.prefs import PrefsStore
from weather_bot.units import Units
from weather_bot.weather_client import UpstreamError


@pytest.fixture
def prefs():
    store = PrefsStore(":memory:")
    yield store
    store.close()


def fake_interaction(user_id: int = 1, done: bool = False):
    i = MagicMock()
    i.user.id = user_id
    i.response.defer = AsyncMock()
    i.response.send_message = AsyncMock()
    i.response.is_done = MagicMock(return_value=done)
    i.followup.send = AsyncMock()
    return i


def test_all_commands_registered(prefs):
    bot = build_bot(FakeProvider(), prefs)
    names = {c.name for c in bot.tree.get_commands()}
    assert names == {"weather", "forecast", "units", "forgetme"}


def test_bot_requests_no_privileged_intents(prefs):
    bot = build_bot(FakeProvider(), prefs)
    assert bot.intents.value == 0
    assert bot.allowed_mentions.everyone is False
    assert bot.allowed_mentions.users is False
    assert bot.allowed_mentions.roles is False


def test_city_option_has_length_limits(prefs):
    bot = build_bot(FakeProvider(), prefs)
    city = next(p for p in bot.tree.get_command("weather").parameters if p.name == "city")
    # For string options Discord reuses min_value/max_value as length bounds.
    assert (city.min_value, city.max_value) == (1, 100)


async def test_weather_defers_first_then_follows_up(prefs):
    bot = build_bot(FakeProvider(), prefs)
    i = fake_interaction()
    await bot.tree.get_command("weather").callback(i, city="Portland")
    i.response.defer.assert_awaited_once()
    i.followup.send.assert_awaited_once()
    assert "Portland" in i.followup.send.await_args.args[0]


async def test_weather_upstream_error_is_replied_not_raised(prefs):
    bot = build_bot(FakeProvider(error=UpstreamError("down")), prefs)
    i = fake_interaction()
    await bot.tree.get_command("weather").callback(i, city="x")
    i.followup.send.assert_awaited_once_with("down")


async def test_forecast_passes_days(prefs):
    provider = FakeProvider()
    bot = build_bot(provider, prefs)
    await bot.tree.get_command("forecast").callback(fake_interaction(), city="Paris", days=3)
    assert provider.calls == [("Paris", 3)]


async def test_units_and_forgetme_are_private_and_persist(prefs):
    bot = build_bot(FakeProvider(), prefs)
    i = fake_interaction(user_id=9)
    choice = app_commands.Choice(name="Imperial", value="imperial")
    await bot.tree.get_command("units").callback(i, system=choice)
    assert prefs.get_units(9) is Units.IMPERIAL
    assert i.response.send_message.await_args.kwargs["ephemeral"] is True

    j = fake_interaction(user_id=9)
    await bot.tree.get_command("forgetme").callback(j)
    assert prefs.get_units(9) is Units.METRIC
    assert j.response.send_message.await_args.kwargs["ephemeral"] is True


async def test_error_handler_cooldown_message(prefs):
    bot = build_bot(FakeProvider(), prefs)
    i = fake_interaction()
    err = app_commands.CommandOnCooldown(app_commands.Cooldown(1, 5.0), 0.4)
    await bot.tree.on_error(i, err)
    msg = i.response.send_message.await_args.args[0]
    assert "1s" in msg  # never "0s"


async def test_error_handler_uses_followup_when_already_responded(prefs):
    bot = build_bot(FakeProvider(), prefs)
    i = fake_interaction(done=True)
    await bot.tree.on_error(i, app_commands.AppCommandError("boom"))
    i.followup.send.assert_awaited_once()
    i.response.send_message.assert_not_awaited()


async def test_error_handler_survives_expired_interaction(prefs):
    bot = build_bot(FakeProvider(), prefs)
    i = fake_interaction()
    i.response.send_message.side_effect = discord.HTTPException(MagicMock(status=404), "gone")
    await bot.tree.on_error(i, app_commands.AppCommandError("boom"))  # must not raise


async def test_setup_hook_survives_sync_failure(prefs):
    bot = build_bot(FakeProvider(), prefs)
    bot.tree.sync = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=429), "rate"))
    await bot.setup_hook()  # must not raise
    bot.tree.sync.assert_awaited_once()
