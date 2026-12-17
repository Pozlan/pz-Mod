from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from database import crud
from database.engine import get_session
from keyboards.config_kb import CATEGORY_BY_KEY
from services import config_service, permissions
from utils.premium_emoji import emoji
from utils.target_resolution import extract_target_user_id

router = Router(name="misc")

HELP_CATEGORIES = {
    "moderation": (
        "/ban /unban /kick\n/mute /unmute [time]\n/warn /unwarn /warns\n"
        "/dwarn /dmute /dban\n/purge (reply)\n/report (reply)"
    ),
    "admin": (
        "/config\n/setrules /rules\n/setwelcome /setgoodbye\n"
        "/blocklist /addblocklist /rmblocklist\n/filter /rmfilter /filters\n"
        "/lock /unlock /locks\n/save /get /notes /clear\n/givexp /resetxp\n/stats"
    ),
    "xp": "/rank [@user]\n/top [N]\n/givexp @user N\n/resetxp @user",
    "misc": "/rules\n/info\n/start /help",
}


def _help_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Moderation", callback_data="help|moderation", style="primary"),
                InlineKeyboardButton(text="Admin", callback_data="help|admin", style="primary"),
            ],
            [
                InlineKeyboardButton(text="XP & Rank", callback_data="help|xp", style="primary"),
                InlineKeyboardButton(text="Misc", callback_data="help|misc", style="primary"),
            ],
        ]
    )


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    if message.chat.type == "private":
        await message.reply(f"{emoji('robot')} Hi! Add me to a group and run /config to set up moderation.")
    else:
        await message.reply(f"{emoji('robot')} I'm up and moderating. Use /help to see what I can do.")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.reply(f"{emoji('info')} <b>Command categories</b> — tap one:", reply_markup=_help_kb())


@router.callback_query(F.data.startswith("help|"))
async def cb_help(callback: CallbackQuery) -> None:
    _, key = callback.data.split("|")
    body = HELP_CATEGORIES.get(key, "")
    await callback.message.edit_text(f"{emoji('info')} <b>{key.title()}</b>\n\n{body}", reply_markup=_help_kb())
    await callback.answer()


@router.message(Command("setrules"))
async def cmd_setrules(message: Message) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Usage: /setrules <text>")
        return
    async with get_session() as session:
        await config_service.set_field(session, message.chat.id, "rules_text", args[1])
    await message.reply(f"{emoji('ok')} Rules updated.")


@router.message(Command("rules"))
async def cmd_rules(message: Message) -> None:
    async with get_session() as session:
        cfg = await config_service.get_config(session, message.chat.id, message.chat.title)
    if not cfg.rules_text:
        await message.reply(f"{emoji('info')} No rules set yet. Admins: use /setrules <text>.")
        return
    await message.reply(f"{emoji('gear')} <b>Rules</b>\n\n{cfg.rules_text}")


@router.message(Command("info"))
async def cmd_info(message: Message) -> None:
    target_id = extract_target_user_id(message) or message.from_user.id
    async with get_session() as session:
        position, xp = await crud.get_rank(session, message.chat.id, target_id)
        warnings = await crud.get_active_warnings(session, message.chat.id, target_id)
    await message.reply(
        f"{emoji('info')} <b>User info</b>\nID: <code>{target_id}</code>\nXP: {xp} (rank #{position})\nActive warnings: {len(warnings)}"
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    async with get_session() as session:
        count = await crud.get_today_stats(session, message.chat.id)
    await message.reply(f"{emoji('chart')} Messages sent today: <b>{count}</b>")


# --- /lock /unlock /locks — command versions of the Anti-Spam lock toggles ---
_LOCK_FIELDS = CATEGORY_BY_KEY["antispam"].controls  # reuse the same schema as /config
_LOCK_NAME_TO_FIELD = {
    c.label.replace("Lock: ", "").lower(): c.field for c in _LOCK_FIELDS if c.type == "toggle" and c.field.startswith("lock_")
}


async def _set_lock(message: Message, locked: bool) -> None:
    if not await permissions.is_admin(message.bot, message.chat.id, message.from_user.id):
        await message.reply(f"{emoji('cross')} Admins only.")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2 or args[1].strip().lower() not in _LOCK_NAME_TO_FIELD:
        options = ", ".join(_LOCK_NAME_TO_FIELD)
        await message.reply(f"Usage: /{'lock' if locked else 'unlock'} <type>\nTypes: {options}")
        return
    field = _LOCK_NAME_TO_FIELD[args[1].strip().lower()]
    async with get_session() as session:
        await config_service.set_field(session, message.chat.id, field, locked)
    await message.reply(f"{emoji('lock') if locked else emoji('unlock')} {args[1].strip().title()} is now {'locked' if locked else 'unlocked'}.")


@router.message(Command("lock"))
async def cmd_lock(message: Message) -> None:
    await _set_lock(message, True)


@router.message(Command("unlock"))
async def cmd_unlock(message: Message) -> None:
    await _set_lock(message, False)


@router.message(Command("locks"))
async def cmd_locks(message: Message) -> None:
    async with get_session() as session:
        cfg = await config_service.get_config(session, message.chat.id, message.chat.title)
    lines = [f"• {name.title()}: {emoji('ok') if getattr(cfg, field) else emoji('cross')}" for name, field in _LOCK_NAME_TO_FIELD.items()]
    await message.reply(f"{emoji('shield')} <b>Locks</b>\n" + "\n".join(lines))
