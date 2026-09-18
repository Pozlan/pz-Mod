from __future__ import annotations

import datetime as dt

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import ChatJoinRequest, Message

from database.engine import get_session
from database.models import ChatConfig
from services import antiraid_service, config_service, moderation_service
from utils.premium_emoji import emoji

router = Router(name="antiraid")


async def check_join_raid(message: Message, cfg: ChatConfig) -> bool:
    """Called from greetings.on_new_members before the welcome message.
    Returns True if a raid was detected and acted on (caller should skip the
    normal welcome for these members)."""
    if cfg.antiraid_mode == "off":
        return False

    count = antiraid_service.record_join(message.chat.id, cfg.antiraid_join_window_sec)
    if count < cfg.antiraid_join_limit:
        return False

    for user in message.new_chat_members:
        if user.is_bot:
            continue
        try:
            if cfg.antiraid_mode == "kick":
                await moderation_service.kick_user(message.bot, message.chat.id, user.id)
            elif cfg.antiraid_mode == "ban":
                await moderation_service.ban_user(message.bot, message.chat.id, user.id)
            elif cfg.antiraid_mode == "mute":
                duration = dt.timedelta(hours=cfg.antiraid_mute_duration_hours) if cfg.antiraid_mute_duration_hours else None
                await moderation_service.mute_user(message.bot, message.chat.id, user.id, duration)
        except TelegramBadRequest:
            pass

    if cfg.antiraid_notice:
        await message.answer(f"{emoji('shield')} Raid detected — {count} joins in {cfg.antiraid_join_window_sec}s. Mode: <b>{cfg.antiraid_mode}</b>.")

    return True


@router.chat_join_request()
async def on_join_request(update: ChatJoinRequest) -> None:
    async with get_session() as session:
        cfg = await config_service.get_config(session, update.chat.id, update.chat.title)
    if not cfg.join_request_protection:
        return

    count = antiraid_service.record_join_request(update.chat.id, cfg.join_request_window_sec)
    if count < cfg.join_request_limit:
        return

    try:
        await update.decline()
    except TelegramBadRequest:
        pass

    if cfg.antiraid_notice:
        await update.bot.send_message(
            update.chat.id,
            f"{emoji('shield')} Join-request raid detected — {count} requests in {cfg.join_request_window_sec}s. Declining.",
        )
