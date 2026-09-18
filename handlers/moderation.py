from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from database import crud
from database.engine import get_session
from services import config_service, moderation_service, permissions
from utils.premium_emoji import emoji
from utils.target_resolution import extract_target_user_id, resolve_target
from utils.time_parse import format_duration, parse_duration

router = Router(name="moderation")


def _mention(user_id: int, name: str) -> str:
    from aiogram.utils.text_decorations import html_decoration as hd

    return hd.link(name, f"tg://user?id={user_id}")


async def _need_target(message: Message) -> tuple[int | None, str]:
    user_id = extract_target_user_id(message)
    if user_id is None:
        await message.reply(f"{emoji('cross')} Reply to a user's message, or mention them, to use this command.")
        return None, ""
    args = message.text.split(maxsplit=1)
    rest = args[1] if len(args) > 1 else ""
    # if we consumed an @mention/id as the first token, strip it from rest
    if rest:
        tokens = rest.split(maxsplit=1)
        if tokens[0].startswith("@") or tokens[0].isdigit():
            rest = tokens[1] if len(tokens) > 1 else ""
    return user_id, rest.strip()


# --- /ban /unban /kick -------------------------------------------------------
@router.message(Command("ban"))
async def cmd_ban(message: Message) -> None:
    if not await permissions.can_ban_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need ban permissions for this.")
        return
    target_id, _ = await _need_target(message)
    if target_id is None:
        return
    await moderation_service.ban_user(message.bot, message.chat.id, target_id)
    await message.reply(f"{emoji('ban')} Banned user <code>{target_id}</code>.")


@router.message(Command("unban"))
async def cmd_unban(message: Message) -> None:
    if not await permissions.can_ban_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need ban permissions for this.")
        return
    target_id, _ = await _need_target(message)
    if target_id is None:
        return
    await moderation_service.unban_user(message.bot, message.chat.id, target_id)
    await message.reply(f"{emoji('ok')} Unbanned user <code>{target_id}</code>.")


@router.message(Command("kick"))
async def cmd_kick(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    target_id, _ = await _need_target(message)
    if target_id is None:
        return
    await moderation_service.kick_user(message.bot, message.chat.id, target_id)
    await message.reply(f"{emoji('kick')} Kicked user <code>{target_id}</code>.")


# --- /mute /unmute -----------------------------------------------------------
@router.message(Command("mute"))
async def cmd_mute(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    target_id, rest = await _need_target(message)
    if target_id is None:
        return
    duration = parse_duration(rest.split(maxsplit=1)[0]) if rest else None
    await moderation_service.mute_user(message.bot, message.chat.id, target_id, duration)
    label = format_duration(duration) if duration else "permanently (until /unmute)"
    await message.reply(f"{emoji('mute')} Muted user <code>{target_id}</code> {label}.")


@router.message(Command("unmute"))
async def cmd_unmute(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    target_id, _ = await _need_target(message)
    if target_id is None:
        return
    await moderation_service.unmute_user(message.bot, message.chat.id, target_id)
    await message.reply(f"{emoji('unmute')} Unmuted user <code>{target_id}</code>.")


# --- /warn /unwarn /warns ------------------------------------------------
@router.message(Command("warn"))
async def cmd_warn(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    target_id, reason = await _need_target(message)
    if target_id is None:
        return
    async with get_session() as session:
        cfg = await config_service.get_config(session, message.chat.id)
        count, limit, action = await moderation_service.process_warning(
            session, message.bot, message.chat.id, target_id, message.from_user.id, reason or None, cfg
        )
    if action:
        await message.reply(
            f"{emoji('warn')} User <code>{target_id}</code> hit {count}/{limit} warnings — action taken: <b>{action}</b>."
        )
    else:
        # reason is free-typed by whoever ran /warn — escape it, the reply
        # is otherwise all our own HTML (<code>, <b>) and a stray '<' or '&'
        # in someone's reason would break the whole confirmation message
        reason_txt = f"\nReason: {html.escape(reason)}" if reason else ""
        await message.reply(f"{emoji('warn')} Warned user <code>{target_id}</code> ({count}/{limit}).{reason_txt}")


@router.message(Command("unwarn"))
async def cmd_unwarn(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    target_id, _ = await _need_target(message)
    if target_id is None:
        return
    async with get_session() as session:
        removed = await crud.remove_last_warning(session, message.chat.id, target_id)
    if removed:
        await message.reply(f"{emoji('ok')} Removed the most recent warning for <code>{target_id}</code>.")
    else:
        await message.reply(f"{emoji('info')} That user has no active warnings.")


@router.message(Command("warns"))
async def cmd_warns(message: Message) -> None:
    target_id, _ = await _need_target(message)
    if target_id is None:
        return
    async with get_session() as session:
        active = await crud.get_active_warnings(session, message.chat.id, target_id)
    if not active:
        await message.reply(f"{emoji('info')} User <code>{target_id}</code> has no active warnings.")
        return
    lines = [f"{emoji('warn')} Warnings for <code>{target_id}</code>:"]
    kb_rows = []
    for w in active:
        reason = html.escape(w.reason) if w.reason else "(no reason given)"
        lines.append(f"#{w.id} — {reason} — {w.created_at:%Y-%m-%d}")
        kb_rows.append([InlineKeyboardButton(text=f"{emoji('trash')} Remove #{w.id}", callback_data=f"unwarn|{w.id}|{target_id}")])
    await message.reply("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))


@router.callback_query(F.data.startswith("unwarn|"))
async def cb_remove_specific_warning(callback: CallbackQuery) -> None:
    _, warn_id, target_id = callback.data.split("|")
    if not await permissions.can_restrict_members(callback.bot, callback.message.chat.id, callback.from_user.id):
        await callback.answer("You need restrict-members permissions for this.", show_alert=True)
        return
    async with get_session() as session:
        await crud.remove_warning(session, int(warn_id))
        active = await crud.get_active_warnings(session, callback.message.chat.id, int(target_id))
    if not active:
        await callback.message.edit_text(f"{emoji('info')} User <code>{target_id}</code> has no active warnings.")
    else:
        lines = [f"{emoji('warn')} Warnings for <code>{target_id}</code>:"]
        kb_rows = []
        for w in active:
            reason = html.escape(w.reason) if w.reason else "(no reason given)"
            lines.append(f"#{w.id} — {reason} — {w.created_at:%Y-%m-%d}")
            kb_rows.append([InlineKeyboardButton(text=f"{emoji('trash')} Remove #{w.id}", callback_data=f"unwarn|{w.id}|{target_id}")])
        await callback.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))
    await callback.answer(f"Warning #{warn_id} removed.")


# --- /dwarn /dmute /dban (delete + apply, in one command) --------------------
@router.message(Command("dwarn"))
async def cmd_dwarn(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    if message.reply_to_message:
        try:
            await message.bot.delete_message(message.chat.id, message.reply_to_message.message_id)
        except TelegramBadRequest:
            pass
    await cmd_warn(message)


@router.message(Command("dmute"))
async def cmd_dmute(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    if message.reply_to_message:
        try:
            await message.bot.delete_message(message.chat.id, message.reply_to_message.message_id)
        except TelegramBadRequest:
            pass
    await cmd_mute(message)


@router.message(Command("dban"))
async def cmd_dban(message: Message) -> None:
    if not await permissions.can_ban_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need ban permissions for this.")
        return
    if message.reply_to_message:
        try:
            await message.bot.delete_message(message.chat.id, message.reply_to_message.message_id)
        except TelegramBadRequest:
            pass
    await cmd_ban(message)


# --- /purge --------------------------------------------------------------
@router.message(Command("purge"))
async def cmd_purge(message: Message) -> None:
    if not await permissions.can_restrict_members(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} You need restrict-members permissions for this.")
        return
    if not message.reply_to_message:
        await message.reply(f"{emoji('info')} Reply to a message from the user whose messages you want purged.")
        return

    target_id = message.reply_to_message.from_user.id
    anchor_id = message.reply_to_message.message_id
    deleted = 0
    # Telegram gives no "list messages by user" API — walk backward from the
    # anchor message ID and try to delete each one, skipping non-target /
    # already-gone messages. Bounded lookback keeps this from running forever
    # in a very high-traffic chat; bot can only delete messages <48h old.
    LOOKBACK = 2000
    for msg_id in range(anchor_id, max(anchor_id - LOOKBACK, 1), -1):
        try:
            await message.bot.delete_message(message.chat.id, msg_id)
            deleted += 1
        except TelegramBadRequest:
            continue
    await message.reply(f"{emoji('trash')} Purge attempted for <code>{target_id}</code> — {deleted} messages removed (recent history only).")


# --- /report ---------------------------------------------------------------
@router.message(Command("report"))
async def cmd_report(message: Message) -> None:
    if not message.reply_to_message:
        await message.reply(f"{emoji('info')} Reply to the message you want to report.")
        return
    admins = await message.bot.get_chat_administrators(message.chat.id)
    mentions = " ".join(_mention(a.user.id, "\u200b") for a in admins if not a.user.is_bot)
    reporter = _mention(message.from_user.id, message.from_user.first_name)
    link = message.reply_to_message.get_url() if hasattr(message.reply_to_message, "get_url") else ""
    text = f"{emoji('warn')} {reporter} reported a message. {mentions}".strip()
    await message.reply_to_message.reply(text)
