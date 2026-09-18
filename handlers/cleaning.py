from __future__ import annotations

import asyncio

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

from database.models import ChatConfig

ADMIN_COMMANDS = {
    "ban", "unban", "kick", "mute", "unmute", "warn", "unwarn", "warns",
    "dwarn", "dmute", "dban", "purge", "config", "setrules", "setwelcome",
    "setgoodbye", "blocklist", "addblocklist", "rmblocklist", "filter",
    "rmfilter", "save", "clear", "givexp", "resetxp", "lock", "unlock",
}

USER_COMMANDS = {
    "rank", "top", "rules", "report", "get", "notes", "info", "start",
    "help", "filters", "locks", "stats",
}


def command_name(message: Message) -> str | None:
    if not message.text or not message.text.startswith("/"):
        return None
    first = message.text.split(maxsplit=1)[0]
    name = first[1:].split("@")[0]  # strip leading / and any @botname suffix
    return name.lower()


async def schedule_delete(bot: Bot, chat_id: int, message_id: int, delay_sec: int) -> None:
    if delay_sec > 0:
        await asyncio.sleep(delay_sec)
    try:
        await bot.delete_message(chat_id, message_id)
    except TelegramBadRequest:
        pass


def fire_and_forget_delete(bot: Bot, chat_id: int, message_id: int, delay_sec: int = 0) -> None:
    asyncio.create_task(schedule_delete(bot, chat_id, message_id, delay_sec))


async def maybe_clean_command_message(message: Message, cfg: ChatConfig) -> None:
    """Call after a command handler has run. Deletes the user's /command
    message itself if the matching cleaning toggle is on."""
    name = command_name(message)
    if name is None:
        return
    if name in ADMIN_COMMANDS and cfg.clean_admin_commands:
        fire_and_forget_delete(message.bot, message.chat.id, message.message_id)
    elif name in USER_COMMANDS and cfg.clean_user_commands:
        fire_and_forget_delete(message.bot, message.chat.id, message.message_id)


async def maybe_clean_service_message(message: Message, cfg: ChatConfig) -> None:
    """Call for new_chat_members/left_chat_member/pinned_message/etc. after
    any welcome/goodbye text has been sent."""
    if cfg.clean_service_messages:
        fire_and_forget_delete(message.bot, message.chat.id, message.message_id)


async def maybe_clean_bot_reply(sent_message: Message, cfg: ChatConfig) -> None:
    """Call with the Message object returned by message.answer()/.reply()
    for a bot-generated reply, if you want it auto-cleaned per config."""
    if cfg.clean_bot_replies:
        fire_and_forget_delete(sent_message.bot, sent_message.chat.id, sent_message.message_id, cfg.clean_bot_replies_delay_sec)
