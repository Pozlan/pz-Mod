"""
Custom (premium) Telegram emoji registry.

Custom emoji IDs are tied to the bot account that has access to them, not to
any one group — but since this codebase is resold and self-hosted per buyer,
we never hardcode a specific pack of IDs in source. Instead each install
drops its own IDs into emoji_pack.json (gitignored) next to this file, or
sets them via env vars. If a glyph is missing, we fall back to a plain
unicode emoji so the bot never breaks on a fresh install before the buyer
has configured their pack.

Usage:
    from utils.premium_emoji import emoji
    text = f"{emoji('ban')} User banned."
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from functools import lru_cache

_PACK_PATH = Path(__file__).parent / "emoji_pack.json"

# unicode fallbacks, keyed the same as the premium pack
_FALLBACKS = {
    "ban": "\U0001F6AB",
    "kick": "\U0001F462",
    "mute": "\U0001F507",
    "unmute": "\U0001F50A",
    "warn": "\u26A0\uFE0F",
    "ok": "\u2705",
    "cross": "\u274C",
    "gear": "\u2699\uFE0F",
    "shield": "\U0001F6E1\uFE0F",
    "robot": "\U0001F916",
    "captcha": "\U0001F522",
    "chart": "\U0001F4CA",
    "star": "\u2B50",
    "lock": "\U0001F512",
    "unlock": "\U0001F513",
    "wave": "\U0001F44B",
    "trash": "\U0001F5D1\uFE0F",
    "back": "\u25C0\uFE0F",
    "plus": "\u2795",
    "minus": "\u2796",
    "info": "\u2139\uFE0F",
}


@lru_cache(maxsize=1)
def _load_pack() -> dict[str, str]:
    """Loads {name: custom_emoji_id} pairs. JSON file takes priority; falls
    back to a single PREMIUM_EMOJI_JSON env var (handy on Render where
    editing files isn't convenient)."""
    if _PACK_PATH.exists():
        return json.loads(_PACK_PATH.read_text())
    raw = os.environ.get("PREMIUM_EMOJI_JSON")
    if raw:
        return json.loads(raw)
    return {}


def emoji(name: str) -> str:
    """Returns an HTML <tg-emoji> tag if a custom emoji ID is configured for
    `name`, otherwise a plain unicode fallback. Use with ParseMode.HTML."""
    pack = _load_pack()
    fallback = _FALLBACKS.get(name, "\u2022")
    custom_id = pack.get(name)
    if not custom_id:
        return fallback
    return f'<tg-emoji emoji-id="{custom_id}">{fallback}</tg-emoji>'
