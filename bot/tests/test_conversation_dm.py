import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.york.cogs.conversation import Conversation


class FakeMemory:
    def __init__(self):
        self.style_notes = []

    def add_style_note(self, user_id, note):
        self.style_notes.append((user_id, note))


class FakeAuthor:
    id = 42
    bot = False
    display_name = "Tester"

    def __str__(self):
        return self.display_name


class FakeChannel:
    id = 123


class FakeMessage:
    def __init__(self, content, *, guild, author=None, mentions=None):
        self.content = content
        self.guild = guild
        self.author = author or FakeAuthor()
        self.channel = FakeChannel()
        self.mentions = mentions or []


class ConversationDMTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.memory = FakeMemory()
        self.bot = SimpleNamespace(
            memory=self.memory,
            user=SimpleNamespace(id=999),
            get_context=AsyncMock(return_value=SimpleNamespace(valid=False)),
        )
        self.cog = Conversation(self.bot)

    async def test_dm_message_replies_without_wake_phrase(self):
        message = FakeMessage("Hello, can you help me?", guild=None)

        with patch.object(self.cog, "respond_to", new_callable=AsyncMock) as respond:
            await self.cog.on_message(message)

        respond.assert_awaited_once_with(
            message.channel,
            message.author,
            "Hello, can you help me?",
            reply_to=message,
        )

    async def test_guild_message_without_wake_or_mention_still_does_not_reply(self):
        message = FakeMessage("Hello, can you help me?", guild=object())

        with patch.object(self.cog, "respond_to", new_callable=AsyncMock) as respond:
            await self.cog.on_message(message)

        respond.assert_not_awaited()

    async def test_guild_wake_phrase_still_replies(self):
        message = FakeMessage("Hey York, hello", guild=object())

        with patch.object(self.cog, "respond_to", new_callable=AsyncMock) as respond:
            await self.cog.on_message(message)

        respond.assert_awaited_once_with(
            message.channel, message.author, "hello", reply_to=message
        )

    async def test_bot_authored_dm_is_ignored(self):
        author = FakeAuthor()
        author.bot = True
        message = FakeMessage("Hello York", guild=None, author=author)

        with patch.object(self.cog, "respond_to", new_callable=AsyncMock) as respond:
            await self.cog.on_message(message)

        respond.assert_not_awaited()
        self.bot.get_context.assert_not_awaited()

    async def test_valid_dm_command_is_not_treated_as_chat(self):
        self.bot.get_context.return_value = SimpleNamespace(valid=True)
        message = FakeMessage("!help", guild=None)

        with patch.object(self.cog, "respond_to", new_callable=AsyncMock) as respond:
            await self.cog.on_message(message)

        respond.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
