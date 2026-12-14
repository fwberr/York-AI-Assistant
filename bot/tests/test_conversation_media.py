import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.york.cogs import conversation


class FakeMemory:
    def __init__(self):
        self.messages = []

    def append_message(self, user_id, role, content):
        self.messages.append((user_id, role, content))

    def transcript_for(self, user_id):
        return [
            {"role": role, "content": content}
            for entry_user_id, role, content in self.messages
            if entry_user_id == user_id
        ]

    def style_notes_for(self, user_id):
        return []


class FakeTyping:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeChannel:
    def __init__(self):
        self.sent = []

    def typing(self):
        return FakeTyping()

    async def send(self, content):
        self.sent.append(content)


class FakeUser:
    id = 42
    display_name = "Tester"

    def __str__(self):
        return self.display_name


class DirectMediaRequestTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.memory = FakeMemory()
        self.channel = FakeChannel()
        self.user = FakeUser()
        self.cog = conversation.Conversation(SimpleNamespace(memory=self.memory))

    async def test_direct_gif_request_fetches_without_calling_ai(self):
        with (
            patch.object(conversation, "fetch_gif_search", new_callable=AsyncMock) as fetch,
            patch.object(conversation.ai, "chat", new_callable=AsyncMock) as chat,
        ):
            fetch.return_value = "https://media.example/astolfo.gif"
            await self.cog.respond_to(
                self.channel, self.user, "send me a gif of astolfo"
            )

        fetch.assert_awaited_once_with("astolfo")
        chat.assert_not_awaited()
        self.assertIn("https://media.example/astolfo.gif", self.channel.sent[0])

    async def test_direct_image_request_fetches_without_calling_ai(self):
        with (
            patch.object(conversation, "fetch_image", new_callable=AsyncMock) as fetch,
            patch.object(conversation.ai, "chat", new_callable=AsyncMock) as chat,
        ):
            fetch.return_value = "https://media.example/landscape.jpg"
            await self.cog.respond_to(
                self.channel, self.user, "could you show me an image of a mountain"
            )

        fetch.assert_awaited_once_with("a mountain")
        chat.assert_not_awaited()
        self.assertIn("https://media.example/landscape.jpg", self.channel.sent[0])

    async def test_incidental_media_mention_still_uses_ai(self):
        with (
            patch.object(conversation.ai, "chat", new_callable=AsyncMock) as chat,
        ):
            chat.return_value = "I can help identify that character."
            await self.cog.respond_to(
                self.channel,
                self.user,
                "I saw a GIF of Astolfo yesterday; do you know who that is?",
            )

        chat.assert_awaited_once()
        self.assertEqual(self.channel.sent, ["I can help identify that character."])

    async def test_direct_fetch_failure_is_reported_without_claiming_success(self):
        with (
            patch.object(conversation, "fetch_gif_search", new_callable=AsyncMock) as fetch,
            patch.object(conversation.ai, "chat", new_callable=AsyncMock) as chat,
        ):
            fetch.return_value = None
            await self.cog.respond_to(
                self.channel, self.user, "send me a gif of astolfo"
            )

        chat.assert_not_awaited()
        self.assertIn("couldn't find a GIF", self.channel.sent[0])
        self.assertNotIn("Here's a GIF", self.channel.sent[0])

    async def test_ai_media_token_behavior_is_preserved(self):
        with (
            patch.object(conversation.ai, "chat", new_callable=AsyncMock) as chat,
            patch.object(conversation, "fetch_gif_search", new_callable=AsyncMock) as fetch,
        ):
            chat.return_value = "[gif:astolfo blush]"
            fetch.return_value = "https://media.example/astolfo-blush.gif"
            await self.cog.respond_to(self.channel, self.user, "Hey York, hello")

        chat.assert_awaited_once()
        fetch.assert_awaited_once_with("astolfo blush")
        self.assertIn("https://media.example/astolfo-blush.gif", self.channel.sent)


if __name__ == "__main__":
    unittest.main()
