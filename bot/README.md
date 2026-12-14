# York

A Jarvis-style Discord bot. Built by Berry.

## Run

Set these environment variables in your hosting provider:
- `DISCORD_BOT_TOKEN`
- `GEMINI_API_KEY`

York uses Google's native Gemini API exclusively for AI text generation. Set
`GEMINI_API_KEY`; the default model is `gemini-3.8-flash`. `YORK_MODEL` may
optionally select another Gemini model. Other provider keys and `YORK_BASE_URL`
are ignored.

Workflow `York Bot` runs `python bot/main.py`.

## How to talk to York

- Say `Hey York` followed by anything to start a conversation.
- Mention `@York` to wake him too.
- While he's "attached", he replies to every following message of yours
  without needing the wake word again — and may speak up on his own.
- To detach him say one of: **enough**, **done**, **set free**, **detach**, **goodbye**.

## Custom emoji

Every accent glyph (`◆ ✦ ❖ ⚒ ◑ ◐ ♛ ✺`) can be swapped for a real custom
emoji from your server. Just set the matching env var in `bot/york/config.py`
to e.g. `<:york_ok:123456789012345678>` and restart.
