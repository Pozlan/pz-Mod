from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from database import crud
from database.engine import get_session
from services import permissions
from utils.premium_emoji import emoji

router = Router(name="blocklist")


@router.message(Command("addblocklist"))
async def cmd_addblocklist(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Usage: /addblocklist <word or phrase>")
        return
    async with get_session() as session:
        await crud.add_blocklist_entry(session, message.chat.id, args[1].strip())
    await message.reply(f"{emoji('ok')} Added to blocklist: <code>{args[1].strip()}</code>")


@router.message(Command("rmblocklist"))
async def cmd_rmblocklist(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Usage: /rmblocklist <word or phrase>")
        return
    async with get_session() as session:
        removed = await crud.remove_blocklist_entry(session, message.chat.id, args[1].strip())
    await message.reply(f"{emoji('ok') if removed else emoji('cross')} {'Removed' if removed else 'Not found'}: <code>{args[1].strip()}</code>")


@router.message(Command("blocklist"))
async def cmd_blocklist(message: Message) -> None:
    async with get_session() as session:
        entries = await crud.list_blocklist(session, message.chat.id)
    if not entries:
        await message.reply(f"{emoji('info')} Blocklist is empty.")
        return
    await message.reply(f"{emoji('shield')} Blocklist:\n" + "\n".join(f"• {e}" for e in entries))
