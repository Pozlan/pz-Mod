from __future__ import annotations

from aiogram import Bot
from aiogram.types import ChatMemberAdministrator, ChatMemberOwner

from app.config import settings


async def get_member(bot: Bot, chat_id: int, user_id: int):
    return await bot.get_chat_member(chat_id, user_id)


def is_owner_or_admin(member) -> bool:
    return isinstance(member, (ChatMemberOwner, ChatMemberAdministrator))


async def is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    if user_id in settings.owner_ids:
        return True
    member = await get_member(bot, chat_id, user_id)
    return is_owner_or_admin(member)


async def can_restrict_members(bot: Bot, chat_id: int, user_id: int) -> bool:
    """Used for /mute /unmute /kick /warn family — requires the Telegram
    'restrict members' admin right (or full owner)."""
    if user_id in settings.owner_ids:
        return True
    member = await get_member(bot, chat_id, user_id)
    if isinstance(member, ChatMemberOwner):
        return True
    if isinstance(member, ChatMemberAdministrator):
        return bool(member.can_restrict_members)
    return False


async def can_ban_members(bot: Bot, chat_id: int, user_id: int) -> bool:
    """/ban and /unban: usable by any moderator holding Telegram's native
    'ban users' permission specifically — per spec, no separate custom role
    system for this."""
    if user_id in settings.owner_ids:
        return True
    member = await get_member(bot, chat_id, user_id)
    if isinstance(member, ChatMemberOwner):
        return True
    if isinstance(member, ChatMemberAdministrator):
        return bool(member.can_restrict_members)  # Bot API exposes ban rights via can_restrict_members
    return False


async def is_config_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    """/config is admin/owner only (any admin, not a specific permission)."""
    return await is_admin(bot, chat_id, user_id)
