"""Short, clear replies when Telegram refuses an action."""
from __future__ import annotations

import logging

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import ExceptionTypeFilter
from aiogram.types import ErrorEvent

from utils.premium_emoji import emoji

router = Router(name="errors")
logger = logging.getLogger("pzmodbot")

# (part of Telegram's error, emoji key, short reply)
_REASONS = (
    ("not enough rights", "lock", "I need admin rights."),
    ("chat_admin_required", "lock", "I need admin rights."),
    ("administrator", "shield", "Can't act on an admin."),
    ("chat owner", "shield", "Can't act on the owner."),
    ("can't restrict self", "robot", "I can't do that to myself."),
    ("user not found", "info", "User not found."),
    ("participant_id_invalid", "info", "User not found."),
)


@router.errors(ExceptionTypeFilter(TelegramBadRequest, TelegramForbiddenError))
async def on_telegram_error(event: ErrorEvent) -> None:
    error = str(event.exception).lower()
    logger.warning("Telegram refused an action: %s", event.exception)
    key, text = next(((k, t) for part, k, t in _REASONS if part in error), ("cross", "Action failed."))

    update = event.update
    if update.callback_query:
        # popups are plain text, so no custom emoji here
        await update.callback_query.answer(text, show_alert=True)
    elif update.message and (update.message.text or "").startswith("/"):
        await update.message.reply(f"{emoji(key)} {text}")
