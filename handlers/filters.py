from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from database import crud
from database.engine import get_session
from database.models import ChatConfig
from services import permissions
from utils.premium_emoji import emoji

router = Router(name="filters")


@router.message(Command("filter"))
async def cmd_filter(message: Message) -> None:
    """/filter <trigger> <response> — auto-replies with `response` whenever
    `trigger` appears in a message. Unlike /blocklist, this never deletes or
    punishes — it's a canned auto-reply."""
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=2)
    if len(args) < 3:
        await message.reply("Usage: /filter <trigger> <response text>")
        return
    _, trigger, response = args
    async with get_session() as session:
        await crud.add_filter(session, message.chat.id, trigger, response)
    await message.reply(f"{emoji('ok')} Filter added: <code>{trigger}</code>")


@router.message(Command("rmfilter"))
async def cmd_rmfilter(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Usage: /rmfilter <trigger>")
        return
    async with get_session() as session:
        removed = await crud.remove_filter(session, message.chat.id, args[1].strip())
    await message.reply(f"{emoji('ok') if removed else emoji('cross')} {'Removed' if removed else 'Not found'}: <code>{args[1].strip()}</code>")


@router.message(Command("filters"))
async def cmd_filters(message: Message) -> None:
    async with get_session() as session:
        entries = await crud.list_filters(session, message.chat.id)
    if not entries:
        await message.reply(f"{emoji('info')} No filters set.")
        return
    await message.reply(f"{emoji('gear')} Filters:\n" + "\n".join(f"• {e.trigger}" for e in entries))


async def check_filters(message: Message, cfg: ChatConfig) -> bool:
    """Called from the message pipeline for ordinary text. Returns True if a
    filter matched and a reply was sent (informational only, never deletes)."""
    text = (message.text or message.caption or "").lower()
    if not text:
        return False
    async with get_session() as session:
        entries = await crud.list_filters(session, message.chat.id)
    for entry in entries:
        if entry.trigger in text:
            await message.reply(entry.response)
            return True
    return False
