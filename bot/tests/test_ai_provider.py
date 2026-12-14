import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.york import ai
from bot.york.config import GEMINI_API_BASE_URL, _resolve_ai_provider


class AIProviderTests(unittest.IsolatedAsyncioTestCase):
    def test_gemini_is_selected_with_the_configured_default_model(self):
        env = {
            "GEMINI_API_KEY": "gemini-key",
            "GROQ_API_KEY": "groq-key",
            "MISTRAL_API_KEY": "mistral-key",
            "OPENAI_API_KEY": "openai-key",
            "AI_INTEGRATIONS_OPENAI_API_KEY": "proxy-key",
            "YORK_BASE_URL": "https://wrong.example/v1",
        }

        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(
                _resolve_ai_provider(),
                ("gemini-key", GEMINI_API_BASE_URL, "gemini-3.8-flash"),
            )

    async def test_chat_uses_gemini_native_route_and_configured_model(self):
        messages = [{"role": "user", "content": "Hello"}]
        generate_content = AsyncMock(return_value="Gemini reply")

        with (
            patch.object(
                ai,
                "settings",
                SimpleNamespace(ai_key="gemini-key", ai_model="gemini-3.8-flash"),
            ),
            patch.object(ai, "_gemini_generate_content", generate_content),
        ):
            response = await ai.chat(messages)

        self.assertEqual(response, "Gemini reply")
        generate_content.assert_awaited_once_with(
            messages, "gemini-3.8-flash", 600, None, None
        )

    async def test_native_request_uses_fixed_gemini_endpoint_and_key_header(self):
        messages = [
            {"role": "system", "content": "Be concise"},
            {"role": "user", "content": "Hello"},
        ]

        class FakeResponse:
            status = 200

            async def json(self, content_type=None):
                return {"candidates": [{"content": {"parts": [{"text": "Hi"}]}}]}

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
            patch.object(ai, "settings", SimpleNamespace(ai_key="gemini-key")),
            patch.object(ai.aiohttp, "ClientSession", side_effect=make_session),
        ):
            result = await ai._gemini_generate_content(
                messages, "gemini-3.8-flash", 600
            )

        fake_session = sessions[0]
        self.assertEqual(result, "Hi")
        self.assertEqual(
            fake_session.kwargs["headers"]["x-goog-api-key"], "gemini-key"
        )
        self.assertEqual(
            fake_session.url,
            f"{GEMINI_API_BASE_URL}/models/gemini-3.8-flash:generateContent",
        )
        self.assertEqual(
            fake_session.payload,
            {
                "contents": [{"role": "user", "parts": [{"text": "Hello"}]}],
                "generationConfig": {"maxOutputTokens": 600},
                "systemInstruction": {"parts": [{"text": "Be concise"}]},
            },
        )

    async def test_missing_gemini_key_does_not_fall_back(self):
        env = {
            "GROQ_API_KEY": "groq-key",
            "MISTRAL_API_KEY": "mistral-key",
            "OPENAI_API_KEY": "openai-key",
        }
        generate_content = AsyncMock()

        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(_resolve_ai_provider(), ("", "", ""))

        with (
            patch.object(ai, "settings", SimpleNamespace(ai_key="")),
            patch.object(ai, "_gemini_generate_content", generate_content),
        ):
            response = await ai.chat([{"role": "user", "content": "Hello"}])

        self.assertIn("Set GEMINI_API_KEY", response)
        generate_content.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
