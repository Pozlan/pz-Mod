from __future__ import annotations

import datetime as dt

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

from database.models import ChatConfig
from services import flood_service, moderation_service
from utils.premium_emoji import emoji

LOCK_FIELDS = {
    "links": "lock_links",
    "stickers": "lock_stickers",
    "gifs": "lock_gifs",
    "media": "lock_media",
    "forwards": "lock_forwards",
    "bots": "lock_bots",
    "games": "lock_games",
    "polls": "lock_polls",
}


def _content_type(message: Message) -> str | None:
    if message.sticker:
        return "stickers"
    if message.animation:
        return "gifs"
    if message.photo or message.video or message.document or message.audio or message.voice or message.video_note:
        return "media"
    if message.game:
        return "games"
    if message.poll:
        return "polls"
    if message.forward_date or message.forward_origin:
        return "forwards"
    if message.via_bot or (message.from_user and message.from_user.is_bot):
        return "bots"
    if message.entities and any(e.type in ("url", "text_link") for e in message.entities):
        return "links"
    if message.text and ("http://" in message.text or "https://" in message.text or "t.me/" in message.text):
        return "links"
    return None


async def check_locks(message: Message, cfg: ChatConfig) -> bool:
    """Deletes the message if it violates an active content lock. Returns
    True if the message was actioned (pipeline should stop)."""
    ctype = _content_type(message)
    if ctype is None:
        return False
    field = LOCK_FIELDS.get(ctype)
    if field and getattr(cfg, field):
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        return True
    return False


async def check_flood(message: Message, cfg: ChatConfig) -> bool:
    """Returns True if the message was actioned (pipeline should stop)."""
    count = flood_service.record_message(message.chat.id, message.from_user.id, cfg.flood_limit_window_sec)
    if count < cfg.flood_limit_count:
        return False

    flood_service.reset_user(message.chat.id, message.from_user.id)
    user_id = message.from_user.id

    try:
        if cfg.flood_action == "mute":
            duration = dt.timedelta(minutes=cfg.flood_mute_duration_min) if cfg.flood_mute_duration_min else None
            await moderation_service.mute_user(message.bot, message.chat.id, user_id, duration)
            note = "muted"
        elif cfg.flood_action == "kick":
            await moderation_service.kick_user(message.bot, message.chat.id, user_id)
            note = "kicked"
        elif cfg.flood_action == "ban":
            await moderation_service.ban_user(message.bot, message.chat.id, user_id)
            note = "banned"
        else:
            note = None
    except TelegramBadRequest:
        # bot lacks restrict/ban rights in this chat — still delete the
        # flood message below instead of leaving the pipeline stuck
        note = None

    try:
        await message.delete()
    except TelegramBadRequest:
        pass

    if note:
        await message.answer(f"{emoji('shield')} Flood detected — <code>{user_id}</code> {note}.")
    return True


async def check_blocklist(message: Message, cfg: ChatConfig, triggers: list[str]) -> bool:
    """Returns True if the message matched a blocklist entry and was actioned."""
    text = (message.text or message.caption or "").lower()
    if not text or not triggers:
        return False
    if not any(trigger in text for trigger in triggers):
        return False

    if cfg.blocklist_delete:
        try:
            await message.delete()
        except TelegramBadRequest:
            pass

    if cfg.blocklist_mute_min:
        duration = dt.timedelta(minutes=cfg.blocklist_mute_min)
        await moderation_service.mute_user(message.bot, message.chat.id, message.from_user.id, duration)

    return True
