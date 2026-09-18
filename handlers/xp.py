from __future__ import annotations

import datetime as dt
import random

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from database import crud
from database.engine import get_session
from database.models import ChatConfig
from services import permissions
from utils.premium_emoji import emoji
from utils.target_resolution import extract_target_user_id

router = Router(name="xp")

XP_PER_MESSAGE_MIN = 1
XP_PER_MESSAGE_MAX = 3
XP_COOLDOWN_SECONDS = 30  # avoid rewarding rapid-fire spam as if it were engagement

_last_award: dict[tuple[int, int], float] = {}


async def award_xp(session: AsyncSession, message: Message, cfg: ChatConfig) -> None:
    if not cfg.xp_enabled or not message.from_user or message.from_user.is_bot:
        return
    import time

    key = (message.chat.id, message.from_user.id)
    now = time.monotonic()
    if now - _last_award.get(key, 0) < XP_COOLDOWN_SECONDS:
        return
    _last_award[key] = now
    await crud.add_xp(session, message.chat.id, message.from_user.id, random.randint(XP_PER_MESSAGE_MIN, XP_PER_MESSAGE_MAX))


@router.message(Command("rank"))
async def cmd_rank(message: Message) -> None:
    target_id = extract_target_user_id(message) or message.from_user.id
    async with get_session() as session:
        position, xp = await crud.get_rank(session, message.chat.id, target_id)
    await message.reply(f"{emoji('star')} Rank #{position} — {xp} XP")


@router.message(Command("top"))
async def cmd_top(message: Message) -> None:
    args = message.text.split(maxsplit=1)
    limit = 10
    if len(args) > 1 and args[1].strip().isdigit():
        limit = max(1, min(50, int(args[1].strip())))
    async with get_session() as session:
        rows = await crud.top_xp(session, message.chat.id, limit)
    if not rows:
        await message.reply(f"{emoji('info')} No XP recorded yet.")
        return
    lines = [f"{i+1}. <code>{r.user_id}</code> — {r.xp} XP" for i, r in enumerate(rows)]
    await message.reply(f"{emoji('star')} <b>Leaderboard</b>\n" + "\n".join(lines))


@router.message(Command("givexp"))
async def cmd_givexp(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    target_id = extract_target_user_id(message)
    args = message.text.split()
    amount = next((int(a) for a in args if a.lstrip("-").isdigit()), None)
    if target_id is None or amount is None:
        await message.reply("Usage: /givexp @user <amount> (or reply to them)")
        return
    async with get_session() as session:
        entry = await crud.add_xp(session, message.chat.id, target_id, amount)
    await message.reply(f"{emoji('ok')} <code>{target_id}</code> now has {entry.xp} XP.")


@router.message(Command("resetxp"))
async def cmd_resetxp(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    target_id = extract_target_user_id(message)
    if target_id is None:
        await message.reply("Usage: /resetxp @user (or reply to them)")
        return
    async with get_session() as session:
        await crud.set_xp(session, message.chat.id, target_id, 0)
    await message.reply(f"{emoji('ok')} XP reset for <code>{target_id}</code>.")
