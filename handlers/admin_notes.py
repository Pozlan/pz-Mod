from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from database import crud
from database.engine import get_session
from services import permissions
from utils.premium_emoji import emoji

router = Router(name="admin_notes")


@router.message(Command("save"))
async def cmd_save(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return

    args = message.text.split(maxsplit=2)
    if message.reply_to_message and len(args) >= 2:
        # /save <name>  as a reply to the content to save
        name = args[1]
        content = message.reply_to_message.text or message.reply_to_message.caption or ""
    elif len(args) >= 3:
        # /save <name> <content>
        name, content = args[1], args[2]
    else:
        await message.reply("Usage: /save <name> <content>  (or reply to a message with /save <name>)")
        return

    if not content:
        await message.reply(f"{emoji('cross')} Nothing to save — the replied message has no text.")
        return

    async with get_session() as session:
        await crud.save_note(session, message.chat.id, name, content)
    await message.reply(f"{emoji('ok')} Saved note <code>{name}</code>. Retrieve it with /get {name} or #{name}.")


@router.message(Command("get"))
async def cmd_get(message: Message) -> None:
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Usage: /get <name>")
        return
    async with get_session() as session:
        note = await crud.get_note(session, message.chat.id, args[1].strip())
    if note is None:
        await message.reply(f"{emoji('info')} No note named <code>{args[1].strip()}</code>.")
        return
    await message.reply(note.content)


@router.message(Command("notes"))
async def cmd_notes(message: Message) -> None:
    async with get_session() as session:
        notes = await crud.list_notes(session, message.chat.id)
    if not notes:
        await message.reply(f"{emoji('info')} No notes saved yet.")
        return
    await message.reply(f"{emoji('gear')} Notes:\n" + "\n".join(f"• {n.name}" for n in notes))


@router.message(Command("clear"))
async def cmd_clear(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Usage: /clear <name>")
        return
    async with get_session() as session:
        removed = await crud.clear_note(session, message.chat.id, args[1].strip())
    await message.reply(f"{emoji('ok') if removed else emoji('cross')} {'Cleared' if removed else 'Not found'}: <code>{args[1].strip()}</code>")
