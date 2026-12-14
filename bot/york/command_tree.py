"""Application-command contexts for York's guild and user installations."""
from __future__ import annotations

import discord
from discord import app_commands


_SERVER_ONLY_COMMANDS = frozenset({
    "addrole",
    "ban",
    "channels",
    "clearwarns",
    "delwarn",
    "kick",
    "leaderboard",
    "lock",
    "members",
    "mute",
    "purge",
    "removerole",
    "roles",
    "serverinfo",
    "slowmode",
    "starboard",
    "unban",
    "unlock",
    "unmute",
    "userinfo",
    "warn",
    "warnings",
})


class YorkCommandTree(app_commands.CommandTree):
    def __init__(self, client: discord.Client):
        super().__init__(
            client,
            allowed_contexts=app_commands.AppCommandContext(
                guild=True,
                dm_channel=True,
                private_channel=True,
            ),
            allowed_installs=app_commands.AppInstallationType(guild=True, user=True),
        )

    def enable_user_install_contexts(self) -> None:
        """Allow slash-command roots in guilds, DMs, and group DMs."""
        for command in self.get_commands():
            # Hybrid commands decorated guild_only still retain their prefix
            # checks; this only enables app-command availability in Discord.
            command.guild_only = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        command_name = interaction.data.get("name")
        if interaction.guild_id is None and command_name in _SERVER_ONLY_COMMANDS:
            if interaction.type is discord.InteractionType.autocomplete:
                await interaction.response.autocomplete([])
            else:
                await interaction.response.send_message(
                    "This command needs a server and can't run in DMs or group DMs. "
                    "Use it in a server where York is installed."
                )
            return False
        return True
