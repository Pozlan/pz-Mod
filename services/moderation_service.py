from __future__ import annotations

import datetime as dt

from aiogram import Bot
from aiogram.types import ChatPermissions
from sqlalchemy.ext.asyncio import AsyncSession

from database import crud
from database.models import ChatConfig

MUTED_PERMISSIONS = ChatPermissions(
    can_send_messages=False,
    can_send_audios=False,
    can_send_documents=False,
    can_send_photos=False,
    can_send_videos=False,
    can_send_video_notes=False,
    can_send_voice_notes=False,
    can_send_polls=False,
    can_send_other_messages=False,
    can_add_web_page_previews=False,
)

UNMUTED_PERMISSIONS = ChatPermissions(
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_polls=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
)


async def mute_user(bot: Bot, chat_id: int, user_id: int, duration: dt.timedelta | None) -> None:
    """duration=None -> permanent (until /unmute)."""
    until = None
    if duration is not None:
        until = dt.datetime.now(dt.timezone.utc) + duration
    await bot.restrict_chat_member(chat_id, user_id, permissions=MUTED_PERMISSIONS, until_date=until)


async def unmute_user(bot: Bot, chat_id: int, user_id: int) -> None:
    await bot.restrict_chat_member(chat_id, user_id, permissions=UNMUTED_PERMISSIONS)


async def ban_user(bot: Bot, chat_id: int, user_id: int, duration: dt.timedelta | None = None) -> None:
    until = None
    if duration is not None:
        until = dt.datetime.now(dt.timezone.utc) + duration
    await bot.ban_chat_member(chat_id, user_id, until_date=until)


async def unban_user(bot: Bot, chat_id: int, user_id: int) -> None:
    await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)


async def kick_user(bot: Bot, chat_id: int, user_id: int) -> None:
    """Telegram has no native 'kick' — ban then immediately unban so they're
    removed but not banned from rejoining."""
    await bot.ban_chat_member(chat_id, user_id)
    await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)


async def apply_warn_action(bot: Bot, chat_id: int, user_id: int, cfg: ChatConfig) -> str:
    """Called once a user's warn count hits cfg.warn_limit. Returns the
    action taken as a string for the confirmation message."""
    if cfg.warn_action == "mute":
        duration = dt.timedelta(hours=cfg.mute_duration_hours) if cfg.mute_duration_hours else None
        await mute_user(bot, chat_id, user_id, duration)
        return "mute"
    if cfg.warn_action == "kick":
        await kick_user(bot, chat_id, user_id)
        return "kick"
    if cfg.warn_action == "ban":
        await ban_user(bot, chat_id, user_id)
        return "ban"
    return "none"


async def process_warning(
    session: AsyncSession, bot: Bot, chat_id: int, user_id: int, issued_by: int, reason: str | None, cfg: ChatConfig
) -> tuple[int, int, str | None]:
    """Adds a warning, and if the user has now hit the limit, applies the
    configured action and clears their active warnings. Returns
    (warn_count, warn_limit, action_taken_or_None)."""
    await crud.add_warning(session, chat_id, user_id, issued_by, reason)
    active = await crud.get_active_warnings(session, chat_id, user_id)
    count = len(active)

    if count >= cfg.warn_limit:
        action = await apply_warn_action(bot, chat_id, user_id, cfg)
        for w in active:
            await crud.remove_warning(session, w.id)
        return count, cfg.warn_limit, action

    return count, cfg.warn_limit, None
