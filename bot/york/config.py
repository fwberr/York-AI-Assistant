"""Centralised settings for York."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


def _resolve_ai_provider() -> tuple[str, str, str]:
    """Return Gemini credentials, its fixed endpoint, and the configured model."""
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    if not gemini_key:
        return "", "", ""

    model = os.getenv("YORK_MODEL", "") or "gemini-3.8-flash"
    return gemini_key, GEMINI_API_BASE_URL, model


_AI_KEY, _AI_URL, _AI_MODEL = _resolve_ai_provider()


def _resolve_data_dir() -> Path:
    """Return a writable data directory, falling back gracefully if the
    configured path isn't accessible (e.g. Render free tier without a disk)."""
    import logging
    candidates = [
        os.getenv("DATA_DIR", ""),
        "bot/data",
        "/tmp/york_data",
    ]
    for candidate in candidates:
        if not candidate:
            continue
        p = Path(candidate)
        try:
            p.mkdir(parents=True, exist_ok=True)
            # Quick write-test
            test = p / ".write_test"
            test.touch()
            test.unlink()
            return p
        except (PermissionError, OSError):
            logging.getLogger("york.config").warning(
                "DATA_DIR %s is not writable, trying fallback…", candidate
            )
    # Last-resort: current working directory
    return Path(".")


@dataclass(frozen=True)
class Emoji:
    ok: str     = os.getenv("YORK_EMOJI_OK",     "◆")
    warn: str   = os.getenv("YORK_EMOJI_WARN",   "◈")
    error: str  = os.getenv("YORK_EMOJI_ERROR",  "✖")
    info: str   = os.getenv("YORK_EMOJI_INFO",   "❖")
    spark: str  = os.getenv("YORK_EMOJI_SPARK",  "✦")
    hammer: str = os.getenv("YORK_EMOJI_HAMMER", "⚒")
    shield: str = os.getenv("YORK_EMOJI_SHIELD", "❘❘")
    boot: str   = os.getenv("YORK_EMOJI_BOOT",   "▶")
    mute: str   = os.getenv("YORK_EMOJI_MUTE",   "◑")
    member: str = os.getenv("YORK_EMOJI_MEMBER", "◉")
    role: str   = os.getenv("YORK_EMOJI_ROLE",   "◐")
    crown: str  = os.getenv("YORK_EMOJI_CROWN",  "♛")
    brain: str  = os.getenv("YORK_EMOJI_BRAIN",  "✺")
    wave: str   = os.getenv("YORK_EMOJI_WAVE",   "～")
    fish: str   = os.getenv("YORK_EMOJI_FISH",   "🎣")
    crate: str  = os.getenv("YORK_EMOJI_CRATE",  "📦")


@dataclass(frozen=True)
class Settings:
    # ---- AI credentials (resolved at startup) ----
    ai_key:   str = field(default_factory=lambda: _AI_KEY)
    ai_url:   str = field(default_factory=lambda: _AI_URL)
    ai_model: str = field(default_factory=lambda: _AI_MODEL)

    # ---- legacy aliases (kept for any code that still reads them) ----
    openai_key:     str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    proxy_key:      str = field(default_factory=lambda: os.getenv("AI_INTEGRATIONS_OPENAI_API_KEY", ""))
    proxy_base_url: str = field(default_factory=lambda: os.getenv("AI_INTEGRATIONS_OPENAI_BASE_URL", ""))
    openai_model:   str = field(default_factory=lambda: _AI_MODEL)   # same resolved value

    # ---- Discord ----
    discord_token: str = field(default_factory=lambda: os.getenv("DISCORD_BOT_TOKEN", ""))

    bot_name: str = "York"
    creator: str  = "Berry"

    # ---- Data persistence ----
    # Set DATA_DIR to a persistent volume path on your host so player
    # data (coins, XP, marriages, warnings) survives bot updates/redeploys.
    # e.g. DATA_DIR=/opt/render/project/src/data  on Render (free tier)
    #      DATA_DIR=/data  on Render paid tier with a mounted disk
    data_dir: Path = field(default_factory=lambda: _resolve_data_dir())

    # ---- Conversation ----
    wake_phrases: tuple[str, ...] = ("hey york", "hi york", "yo york", "york,", "york!")
    detach_phrases: tuple[str, ...] = (
        "enough", "done", "set free", "detach", "goodbye", "bye york", "stand down",
    )

    # ---- Colours ----
    accent_color:  int = 0x6E5BFF
    success_color: int = 0x4ADE80
    warn_color:    int = 0xFACC15
    danger_color:  int = 0xF87171

    # ---- Proactive ----
    proactive_min_minutes: int = 35
    proactive_max_minutes: int = 95

    history_limit: int = 12

    emoji: Emoji = field(default_factory=Emoji)


settings = Settings()
