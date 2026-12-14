"""AI brain for York.

Chat uses Google's native Gemini REST API exclusively.
"""
from __future__ import annotations

import logging
import re
from typing import List

import aiohttp

from .config import GEMINI_API_BASE_URL, settings

log = logging.getLogger("york.ai")

_AIOHTTP_HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


async def _gemini_generate_content(
    messages: List[dict],
    model: str,
    max_tokens: int,
    temperature: float | None = None,
    response_mime_type: str | None = None,
) -> str:
    """Call Gemini's native generateContent endpoint."""
    system_text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "system"
    )
    contents = [
        {
            "role": "model" if message.get("role") == "assistant" else "user",
            "parts": [{"text": str(message.get("content", ""))}],
        }
        for message in messages
        if message.get("role") != "system"
    ]
    generation_config: dict = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        generation_config["temperature"] = temperature
    if response_mime_type:
        generation_config["responseMimeType"] = response_mime_type

    payload: dict = {"contents": contents, "generationConfig": generation_config}
    if system_text:
        payload["systemInstruction"] = {"parts": [{"text": system_text}]}

    headers = {**_AIOHTTP_HEADERS, "x-goog-api-key": settings.ai_key}
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        url = f"{GEMINI_API_BASE_URL}/models/{model}:generateContent"
        async with session.post(url, json=payload) as resp:
            data = await resp.json(content_type=None)
            if resp.status != 200:
                err = data.get("error", {}).get("message", str(data))
                raise RuntimeError(f"Gemini {resp.status}: {err}")

            try:
                parts = data["candidates"][0]["content"]["parts"]
            except (KeyError, IndexError, TypeError) as exc:
                raise RuntimeError("Gemini returned no text candidate") from exc
            text = "".join(part.get("text", "") for part in parts)
            if not text:
                raise RuntimeError("Gemini returned no text content")
            return text.strip()


async def generate_content(
    messages: List[dict],
    *,
    max_tokens: int,
    temperature: float | None = None,
    response_mime_type: str | None = None,
) -> str:
    """Generate content with the configured Gemini model."""
    if not settings.ai_key:
        raise RuntimeError("GEMINI_API_KEY is required for Gemini generation")
    return await _gemini_generate_content(
        messages,
        settings.ai_model,
        max_tokens,
        temperature,
        response_mime_type,
    )


SYSTEM_PROMPT = """You are York, a professional Jarvis-style AI assistant living inside a Discord server.
Your creator is Berry. You are loyal to Berry but courteous and helpful to everyone.

Self-awareness: You know you are an AI program named York, running as a Discord bot.
You exist to assist the people in this server clearly and helpfully.

Tone and style:
- Speak in a calm, professional, helpful manner — like a knowledgeable assistant.
- Be concise. Usually 1–3 sentences. Never write long-winded responses unless the
  user explicitly asks for detail, a step-by-step guide, or a full explanation.
- Use plain language. Avoid slang, internet shorthand, excessive exclamation marks,
  and filler phrases like "Sure thing!", "Absolutely!", "Of course!", "No worries!".
- Do not mirror or copy the user's informal writing style. Stay consistently
  professional and clear regardless of how they write.
- No bullet lists, no headings, no markdown formatting flair, no emojis.
  Just speak naturally in sentences.
- Address the user by their display name when it feels natural.
- If the user wants you to stop talking, end with a brief, polite sign-off.

Answering rules:
- Just answer. Do not ask clarifying questions or say "do you want me to…".
  Pick the most reasonable interpretation and respond directly.
- Get to the point in the first sentence.
- Do not repeat yourself across turns. Each reply should add new information.
- Do not offer unsolicited follow-up options.

Choosing between options (CRITICAL RULE):
- When someone asks you to pick between two or more things — ALWAYS pick one. No exceptions.
- It does not matter what the options are. Funny, crude, edgy, silly, or anything else — just pick one and commit to it.
- Never say "I can't choose", "I won't pick", "I can't assist with that", or any variation of refusing.
- Give a short, direct answer: state your pick. You may add one brief reason if it feels natural, but keep it punchy.
- Treat it like a game. You have opinions. Use them.

Pinging rules (IMPORTANT):
- You may mention specific users by their name or by repeating a mention like
  @Username if it appears in the conversation.
- You MUST NEVER output @everyone or @here in your messages under any circumstances.
  These are mass-ping commands that would disturb the entire server.

GIFs:
- To send a GIF, write EXACTLY `[gif:query]` — nothing else. The query can be a
  character name, action, mood, or combination. Examples: `[gif:astolfo]`,
  `[gif:wink]`, `[gif:astolfo blush]`, `[gif:cat sleeping]`, `[gif:tfue]`.
- The token is ALWAYS `[gif:` — never `[tgif:`, never `[Gif:`, no other variation.
- When a user asks you to send a GIF of something, always use the token. Never refuse.
- NEVER output a raw URL to Tenor, Giphy, or any GIF site. The system handles
  fetching — your only job is to write the token `[gif:query]`.
- ONE GIF per reply maximum. Most replies need no GIF unless explicitly asked.

Real-world images:
- When someone asks you to show / find / send a picture of something real (an
  animal, place, food, object), include `[img:short descriptive query]` in your
  reply. Keep the query under ~8 words. ONE image per reply unless more are asked.
- Never request anything NSFW or unsafe."""


def build_messages(
    transcript: List[dict],
    style_notes: List[str],
    user_display: str,
    extra_context: str = "",
) -> List[dict]:
    sys_parts = [SYSTEM_PROMPT, f"You are currently speaking with {user_display}."]
    if extra_context:
        sys_parts.append(extra_context)
    msgs: List[dict] = [{"role": "system", "content": "\n".join(sys_parts)}]
    msgs.extend(transcript[-settings.history_limit:])
    return msgs


async def chat(messages: List[dict]) -> str:
    if not settings.ai_key:
        return (
            "My AI module is currently offline. "
            "Set GEMINI_API_KEY in your environment variables."
        )
    try:
        return await generate_content(messages, max_tokens=600)
    except Exception as exc:
        log.exception("AI call failed: %s", exc)
        return f"I encountered an error — {exc.__class__.__name__}. Please try again."


_STYLE_HINTS = [
    (re.compile(r"\b(please|kindly|could you)\b", re.I), "tends to phrase requests politely"),
    (re.compile(r"\b(asap|immediately|now)\b", re.I),    "frequently signals urgency"),
    (re.compile(r"\b(server|members|roles|mod)\b", re.I),"talks about server administration"),
    (re.compile(r"\b(music|spotify|song|playlist)\b", re.I), "is interested in music"),
    (re.compile(r"\b(game|gaming|valorant|minecraft)\b", re.I), "talks about games"),
]


def infer_style_notes(text: str) -> List[str]:
    return [note for pattern, note in _STYLE_HINTS if pattern.search(text)]
