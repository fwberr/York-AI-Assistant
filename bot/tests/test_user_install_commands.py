import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord
from discord import app_commands
from discord.ext import commands
from discord.ext.commands.view import StringView

from bot.york.command_tree import YorkCommandTree
from bot.york.cogs.fun import Fun


class UserInstallCommandTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = discord.Client(intents=discord.Intents.none())
        self.tree = YorkCommandTree(self.client)

    def tearDown(self):
        self.client._connection.clear()

    async def test_commands_are_enabled_for_user_installs_and_group_dms(self):
        @app_commands.command(name="example", description="Test command")
        async def example(interaction: discord.Interaction):
            pass

        example.guild_only = True
        self.tree.add_command(example)
        self.tree.enable_user_install_contexts()
        command = example.to_dict(self.tree)

        self.assertEqual(command["contexts"], [0, 1, 2])
        self.assertEqual(command["integration_types"], [0, 1])
        self.assertFalse(example.guild_only)

    async def test_server_only_command_gets_clear_group_dm_response(self):
        interaction = type(
            "FakeInteraction",
            (),
            {
                "data": {"name": "purge"},
                "guild_id": None,
                "type": discord.InteractionType.application_command,
                "response": type(
                    "FakeResponse",
                    (),
                    {"send_message": AsyncMock()},
                )(),
            },
        )()

        allowed = await self.tree.interaction_check(interaction)

        self.assertFalse(allowed)
        interaction.response.send_message.assert_awaited_once()
        self.assertIn(
            "can't run in DMs or group DMs",
            interaction.response.send_message.await_args.args[0],
        )

    async def test_server_only_autocomplete_returns_empty_choices(self):
        response = type("FakeResponse", (), {"autocomplete": AsyncMock()})()
        interaction = type(
            "FakeInteraction",
            (),
            {
                "data": {"name": "purge"},
                "guild_id": None,
                "type": discord.InteractionType.autocomplete,
                "response": response,
            },
        )()

        allowed = await self.tree.interaction_check(interaction)

        self.assertFalse(allowed)
        response.autocomplete.assert_awaited_once_with([])

    async def test_dm_compatible_command_is_not_blocked(self):
        interaction = type(
            "FakeInteraction",
            (),
            {
                "data": {"name": "daily"},
                "guild_id": None,
            },
        )()

        self.assertTrue(await self.tree.interaction_check(interaction))

    async def test_social_action_sends_gif_via_context_followup(self):
        user = type(
            "FakeUser",
            (),
            {
                "id": 42,
                "mention": "<@42>",
            },
        )()
        channel = type("FakeChannel", (), {"send": AsyncMock()})()
        response_state = {"done": False}

        async def send_initial_response(**kwargs):
            response_state["done"] = True
            return SimpleNamespace(resource=None)

        followup = type(
            "FakeFollowup",
            (),
            {"send": AsyncMock(return_value=object())},
        )()
        interaction = SimpleNamespace(
            guild_id=None,
            is_expired=lambda: False,
            response=SimpleNamespace(
                is_done=lambda: response_state["done"],
                send_message=AsyncMock(side_effect=send_initial_response),
            ),
            followup=followup,
            original_response=AsyncMock(return_value=object()),
        )
        message = SimpleNamespace(
            _state=self.client._connection,
            author=user,
            channel=channel,
        )
        ctx = commands.Context(
            message=message,
            bot=self.client,
            view=StringView(""),
            interaction=interaction,
        )
        cog = Fun(self.client)

        container = object()
        with (
            patch("bot.york.cogs.fun._load", return_value={}),
            patch("bot.york.cogs.fun._profile", return_value={}),
            patch("bot.york.cogs.fun._grant_xp", return_value=(False, 1, 0)),
            patch("bot.york.cogs.fun._save"),
            patch(
                "bot.york.cogs.fun._fetch_gif",
                new_callable=AsyncMock,
                return_value="https://media.example/kiss.gif",
            ),
            patch("bot.york.cogs.fun.v2.build", return_value=container),
        ):
            await cog._social(
                ctx,
                user,
                "kiss",
                "kisses themselves.",
                "kisses",
                "kisses_given",
            )

        interaction.response.send_message.assert_awaited_once()
        self.assertIs(
            interaction.response.send_message.await_args.kwargs["embed"],
            container,
        )
        interaction.original_response.assert_awaited_once()
        followup.send.assert_awaited_once()
        self.assertEqual(
            followup.send.await_args.kwargs["content"],
            "https://media.example/kiss.gif",
        )
        self.assertTrue(followup.send.await_args.kwargs["wait"])
        channel.send.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
