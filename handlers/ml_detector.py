from __future__ import annotations

import datetime as dt
import html

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

from app.config import settings
from database.models import ChatConfig, UserChatProfile
from services import ml_service, moderation_service
from utils.premium_emoji import emoji


def _confidence_bar(pct: int, width: int = 10) -> str:
    filled = round(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


async def _post_log(message: Message, cfg: ChatConfig, result: ml_service.MLResult, trust_mod: int, action_label: str) -> None:
    log_chat = cfg.ml_log_chat_id or settings.default_log_chat_id
    if not log_chat:
        return
    label = ml_service.CATEGORY_LABELS.get(result.category, result.category)
    effective = max(0, result.confidence - trust_mod)
    bar = _confidence_bar(effective)
    # message parse_mode defaults to HTML (app/bot.py) — anything user-supplied
    # (username, message text) must be escaped or a stray '<' / '&' breaks the
    # parse and the whole log send silently dies in the except below.
    username = html.escape(message.from_user.username) if message.from_user.username else "—"
    snippet = html.escape((message.text or message.caption or "")[:500])
    text = (
        f"{emoji('robot')} <b>ML Detector</b>\n"
        f"From: <code>{message.from_user.id}</code> (@{username})\n"
        f"Trust modifier: -{trust_mod}\n"
        f"Action: <b>{action_label}</b>\n"
        f"{label} [ml]: {effective}% {bar}\n\n"
        f"<i>{snippet}</i>"
    )
    try:
        await message.bot.send_message(log_chat, text)
    except TelegramBadRequest:
        pass


async def run_ml_detector(message: Message, cfg: ChatConfig, profile: UserChatProfile) -> bool:
    """Returns True if the pipeline should stop (message deleted/actioned)."""
    if not cfg.ml_enabled:
        return False
    text = message.text or message.caption or ""
    if not text.strip():
        return False

    result = await ml_service.classify_message(text)
    if result is None or result.category == "clean":
        return False
    if not ml_service.category_enabled(cfg, result.category):
        return False

    trust_mod = ml_service.trust_modifier(profile.is_premium, profile.message_count)
    effective = max(0, result.confidence - trust_mod)

    if effective >= cfg.ml_warn_threshold:
        action_label = "Delete + warn"
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        if cfg.ml_mute_duration_min:
            duration = dt.timedelta(minutes=cfg.ml_mute_duration_min)
            try:
                await moderation_service.mute_user(message.bot, message.chat.id, message.from_user.id, duration)
            except TelegramBadRequest:
                # bot lost/never had restrict rights in this chat — message is
                # still deleted and logged above, just don't blow up the pipeline
                pass
        await _post_log(message, cfg, result, trust_mod, action_label)
        return True

    if effective >= cfg.ml_delete_threshold:
        action_label = "Silent delete"
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        await _post_log(message, cfg, result, trust_mod, action_label)
        return True

    if effective >= cfg.ml_log_threshold:
        action_label = "Logged (kept)"
        await _post_log(message, cfg, result, trust_mod, action_label)
        return False

    return False
