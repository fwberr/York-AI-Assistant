import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.york import ai
from bot.york.config import _resolve_ai_provider


class AIProviderTests(unittest.IsolatedAsyncioTestCase):
    def test_groq_is_selected_even_when_other_provider_keys_are_present(self):
        env = {
            "GROQ_API_KEY": "groq-key",
            "MISTRAL_API_KEY": "mistral-key",
            "GEMINI_API_KEY": "gemini-key",
            "OPENAI_API_KEY": "openai-key",
            "AI_INTEGRATIONS_OPENAI_API_KEY": "proxy-key",
            "AI_INTEGRATIONS_OPENAI_BASE_URL": "https://proxy.example/v1",
            "YORK_BASE_URL": "https://wrong.example/v1",
            "YORK_MODEL": "groq-model",
        }

        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(
                _resolve_ai_provider(),
                ("groq-key", "https://api.groq.com/openai/v1", "groq-model"),
            )

    async def test_chat_uses_groq_route(self):
        groq_chat = AsyncMock(return_value="Groq reply")
        messages = [{"role": "user", "content": "Hello"}]

        with (
            patch.object(
                ai,
                "settings",
                SimpleNamespace(
                    ai_key="groq-key",
                    ai_model="groq-model",
                    ai_url="https://wrong.example/v1",
                ),
            ),
            patch.object(ai, "_groq_chat", groq_chat),
        ):
            response = await ai.chat(messages)

        self.assertEqual(response, "Groq reply")
        groq_chat.assert_awaited_once_with(messages, "groq-model", 600)

    async def test_missing_groq_key_does_not_fall_back(self):
        env = {
            "MISTRAL_API_KEY": "mistral-key",
            "GEMINI_API_KEY": "gemini-key",
            "OPENAI_API_KEY": "openai-key",
            "AI_INTEGRATIONS_OPENAI_API_KEY": "proxy-key",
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
