import unittest
from unittest.mock import AsyncMock

import discord
from discord import app_commands

from bot.york.command_tree import YorkCommandTree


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


if __name__ == "__main__":
    unittest.main()
