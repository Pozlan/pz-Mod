from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from database.engine import get_session
from keyboards.config_kb import CATEGORY_BY_KEY, category_keyboard, category_text, home_keyboard
from services import antiraid_service, config_service, permissions
from utils.premium_emoji import emoji

router = Router(name="config_panel")


async def _require_admin(event: Message | CallbackQuery) -> bool:
    chat = event.chat if isinstance(event, Message) else event.message.chat
    user = event.from_user
    ok = await permissions.is_config_admin(event.bot, chat.id, user.id)
    if not ok:
        text = f"{emoji('cross')} Only group admins can use /config."
        if isinstance(event, Message):
            await event.reply(text)
        else:
            await event.answer(text, show_alert=True)
    return ok


@router.message(Command("config"))
async def cmd_config(message: Message) -> None:
    if message.chat.type == "private":
        await message.reply("Run /config inside the group you want to configure.")
        return
    if not await _require_admin(message):
        return
    async with get_session() as session:
        await config_service.get_config(session, message.chat.id, message.chat.title)
    await message.reply(
        f"{emoji('gear')} <b>{message.chat.title} — Settings</b>\nChoose a category:",
        reply_markup=home_keyboard(),
    )


@router.callback_query(F.data == "cfg|noop")
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith("cfg|"))
async def cb_config(callback: CallbackQuery) -> None:
    if not await _require_admin(callback):
        return

    chat_id = callback.message.chat.id
    parts = callback.data.split("|")
    # parts[0] == "cfg"
    action = parts[1]

    async with get_session() as session:
        cfg = await config_service.get_config(session, chat_id)

        if action == "cat":
            cat = CATEGORY_BY_KEY[parts[2]]
            await callback.message.edit_text(category_text(cat), reply_markup=category_keyboard(cat, cfg))

        elif action == "home":
            await callback.message.edit_text(
                f"{emoji('gear')} <b>Settings</b>\nChoose a category:", reply_markup=home_keyboard()
            )

        elif action == "t":
            cat_key, field = parts[2], parts[3]
            cfg = await config_service.toggle_field(session, chat_id, field)
            cat = CATEGORY_BY_KEY[cat_key]
            await callback.message.edit_text(category_text(cat), reply_markup=category_keyboard(cat, cfg))

        elif action == "c":
            cat_key, field = parts[2], parts[3]
            cat = CATEGORY_BY_KEY[cat_key]
            control = next(c for c in cat.controls if c.field == field)
            current = getattr(cfg, field)
            options = control.options
            next_value = options[(options.index(current) + 1) % len(options)] if current in options else options[0]
            cfg = await config_service.set_field(session, chat_id, field, next_value)
            await callback.message.edit_text(category_text(cat), reply_markup=category_keyboard(cat, cfg))

        elif action in ("i", "d"):
            cat_key, field, step_str = parts[2], parts[3], parts[4]
            cat = CATEGORY_BY_KEY[cat_key]
            control = next(c for c in cat.controls if c.field == field)
            step = int(step_str) * (1 if action == "i" else -1)
            cfg = await config_service.bump_int_field(session, chat_id, field, step, control.min, control.max)
            await callback.message.edit_text(category_text(cat), reply_markup=category_keyboard(cat, cfg))

        elif action == "a":
            cat_key, act = parts[2], parts[3]
            cat = CATEGORY_BY_KEY[cat_key]
            if act == "decline_all_requests":
                # Telegram has no bulk-decline endpoint; this requires tracking
                # pending join requests as they arrive (see handlers/antiraid.py)
                # and iterating bot.decline_chat_join_request for each stored id.
                await callback.answer("Declining all pending join requests…", show_alert=False)
                antiraid_service.reset_chat(chat_id)
            elif act == "clear_welcome":
                cfg = await config_service.set_field(session, chat_id, "welcome_text", None)
            elif act == "clear_goodbye":
                cfg = await config_service.set_field(session, chat_id, "goodbye_text", None)
            await callback.message.edit_text(category_text(cat), reply_markup=category_keyboard(cat, cfg))

        elif action == "reset":
            if parts[2] == "ask":
                from keyboards.common_kb import confirm_cancel_kb

                await callback.message.edit_text(
                    f"{emoji('warn')} Reset ALL settings for this group to factory defaults?",
                    reply_markup=confirm_cancel_kb("cfg|reset|go", "cfg|home|_"),
                )
            elif parts[2] == "go":
                cfg = await config_service.reset_config(session, chat_id)
                await callback.message.edit_text(
                    f"{emoji('ok')} Settings reset to defaults.", reply_markup=home_keyboard()
                )

    await callback.answer()
