from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from database.engine import get_session
from handlers.antiraid import check_join_raid
from handlers.captcha import issue_captcha
from handlers.cleaning import maybe_clean_service_message
from services import config_service, permissions
from utils.premium_emoji import emoji
from utils.text_vars import SUPPORTED_VARS, render_template

router = Router(name="greetings")

DEFAULT_WELCOME = "Welcome, {mention}, to {chat}! 👋"
DEFAULT_GOODBYE = "{first} has left {chat}."


@router.message(Command("setwelcome"))
async def cmd_setwelcome(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply(f"Usage: /setwelcome <text>\nVariables: {' '.join(SUPPORTED_VARS)}")
        return
    async with get_session() as session:
        await config_service.set_field(session, message.chat.id, "welcome_text", args[1])
        await config_service.set_field(session, message.chat.id, "welcome_enabled", True)
    await message.reply(f"{emoji('ok')} Welcome message set.")


@router.message(Command("setgoodbye"))
async def cmd_setgoodbye(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply(f"Usage: /setgoodbye <text>\nVariables: {' '.join(SUPPORTED_VARS)}")
        return
    async with get_session() as session:
        await config_service.set_field(session, message.chat.id, "goodbye_text", args[1])
        await config_service.set_field(session, message.chat.id, "goodbye_enabled", True)
    await message.reply(f"{emoji('ok')} Goodbye message set.")


@router.message(F.new_chat_members)
async def on_new_members(message: Message) -> None:
    async with get_session() as session:
        cfg = await config_service.get_config(session, message.chat.id, message.chat.title)

    if await check_join_raid(message, cfg):
        return  # raided members were kicked/banned/muted — skip the welcome

    template = cfg.welcome_text or DEFAULT_WELCOME
    for user in message.new_chat_members:
        if user.is_bot:
            continue
        if cfg.welcome_enabled:
            await message.answer(render_template(template, user, message.chat))
        if cfg.captcha_enabled:
            await issue_captcha(message, cfg, user)
    await maybe_clean_service_message(message, cfg)


@router.message(F.left_chat_member)
async def on_left_member(message: Message) -> None:
    async with get_session() as session:
        cfg = await config_service.get_config(session, message.chat.id, message.chat.title)
    user = message.left_chat_member
    if user.is_bot:
        return
    template = cfg.goodbye_text or DEFAULT_GOODBYE
    if cfg.goodbye_enabled:
        await message.answer(render_template(template, user, message.chat))
    await maybe_clean_service_message(message, cfg)
