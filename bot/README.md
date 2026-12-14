# York

A Jarvis-style Discord bot. Built by Berry.

## Run

Set these environment variables in your hosting provider:
- `DISCORD_BOT_TOKEN`
- `GROQ_API_KEY`

York uses Groq exclusively for AI text generation with the pinned
`openai/gpt-oss-120b` model. Set `GROQ_API_KEY`; `YORK_MODEL`, custom base URLs,
and other provider keys are ignored.

Workflow `York Bot` runs `python bot/main.py`.

## How to talk to York

- Say `Hey York` followed by anything to start a conversation.
- In a one-to-one DM, message York directly. In a group DM, use slash commands after adding York as a user-installed app.
- Mention `@York` to wake him too.
- While he's "attached", he replies to every following message of yours
  without needing the wake word again — and may speak up on his own.
- To detach him say one of: **enough**, **done**, **set free**, **detach**, **goodbye**.

## Enable York in group DMs

1. In the [Discord Developer Portal](https://discord.com/developers/applications), select York and open **Installation**.
2. Enable **User Install** under installation contexts. Keep **Guild Install** enabled for normal server use.
3. Under **Default Install Settings → User Install**, select the `applications.commands` scope. The install link should be Discord's provided install link or another link configured to include that scope.
4. Save the settings, open the install link while signed into Discord, choose **Add to My Apps**, and authorize York.
5. In a group DM, use the app/plus button or type `/` and select York's command.

Commands needing a server (such as moderation, server insights, and starboard) remain listed but respond that they must be run in a server. You must still install York in a server to use its regular server features.

## Custom emoji

Every accent glyph (`◆ ✦ ❖ ⚒ ◑ ◐ ♛ ✺`) can be swapped for a real custom
emoji from your server. Just set the matching env var in `bot/york/config.py`
to e.g. `<:york_ok:123456789012345678>` and restart.
