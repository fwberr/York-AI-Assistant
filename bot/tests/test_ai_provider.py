import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.york import ai
from bot.york.config import GROQ_API_BASE_URL, GROQ_CHAT_MODEL, _resolve_ai_provider


class AIProviderTests(unittest.IsolatedAsyncioTestCase):
    def test_groq_is_selected_and_model_is_pinned_despite_stale_settings(self):
        env = {
            "GROQ_API_KEY": "groq-key",
            "GEMINI_API_KEY": "gemini-key",
            "MISTRAL_API_KEY": "mistral-key",
            "OPENAI_API_KEY": "openai-key",
            "AI_INTEGRATIONS_OPENAI_API_KEY": "proxy-key",
            "YORK_BASE_URL": "https://wrong.example/v1",
            "YORK_MODEL": "gemini-3.8-flash",
        }

        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(
                _resolve_ai_provider(),
                ("groq-key", GROQ_API_BASE_URL, GROQ_CHAT_MODEL),
            )

    async def test_chat_uses_groq_with_the_pinned_model(self):
        messages = [{"role": "user", "content": "Hello"}]
        groq_chat = AsyncMock(return_value="Groq reply")

        with (
            patch.object(
                ai,
                "settings",
                SimpleNamespace(ai_key="groq-key", ai_model=GROQ_CHAT_MODEL),
            ),
            patch.object(ai, "_groq_chat", groq_chat),
        ):
            response = await ai.chat(messages)

        self.assertEqual(response, "Groq reply")
        groq_chat.assert_awaited_once_with(messages, GROQ_CHAT_MODEL, 600, None, None)

    async def test_request_uses_fixed_groq_endpoint_and_bearer_key(self):
        messages = [{"role": "user", "content": "Hello"}]

        class FakeResponse:
            status = 200

            async def json(self, content_type=None):
                return {"choices": [{"message": {"content": "Hi"}}]}

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

        class FakeSession:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def post(self, url, *, json):
                self.url = url
                self.payload = json
                return FakeResponse()

        sessions = []

        def make_session(**kwargs):
            session = FakeSession(**kwargs)
            sessions.append(session)
            return session

        with (
            patch.object(ai, "settings", SimpleNamespace(ai_key="groq-key")),
            patch.object(ai.aiohttp, "ClientSession", side_effect=make_session),
        ):
            result = await ai._groq_chat(messages, GROQ_CHAT_MODEL, 600)

        fake_session = sessions[0]
        self.assertEqual(result, "Hi")
        self.assertEqual(
            fake_session.kwargs["headers"]["Authorization"], "Bearer groq-key"
        )
        self.assertEqual(
            fake_session.url,
            f"{GROQ_API_BASE_URL}/chat/completions",
        )
        self.assertEqual(
            fake_session.payload,
            {
                "model": GROQ_CHAT_MODEL,
                "messages": messages,
                "max_tokens": 600,
            },
        )

    async def test_missing_groq_key_does_not_fall_back(self):
        env = {
            "GEMINI_API_KEY": "gemini-key",
            "MISTRAL_API_KEY": "mistral-key",
            "OPENAI_API_KEY": "openai-key",
        }
        groq_chat = AsyncMock()

        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(_resolve_ai_provider(), ("", "", ""))

        with (
            patch.object(ai, "settings", SimpleNamespace(ai_key="")),
            patch.object(ai, "_groq_chat", groq_chat),
        ):
            response = await ai.chat([{"role": "user", "content": "Hello"}])

        self.assertIn("Set GROQ_API_KEY", response)
        groq_chat.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
