from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from database import crud
from database.engine import get_session
from handlers.antispam import check_blocklist, check_flood, check_locks
from handlers.filters import check_filters
from handlers.ml_detector import run_ml_detector
from handlers.xp import award_xp
from services import config_service

router = Router(name="message_pipeline")


@router.message(F.chat.type.in_({"group", "supergroup"}), ~F.text.startswith("/"))
async def pipeline(message: Message) -> None:
    """This is the ONE catch-all handler for ordinary group messages. It must
    stay a single handler (not several competing ones) because aiogram stops
    routing an update once a handler matches it — splitting these checks into
    separate @router.message() handlers would mean only the first one ever
    runs. Order matters: cheapest/most-certain checks (locks, flood,
    blocklist) run before the ML API call."""
    async with get_session() as session:
        cfg = await config_service.get_config(session, message.chat.id, message.chat.title)

        if message.from_user:
            profile = await crud.touch_user_profile(
                session,
                message.chat.id,
                message.from_user.id,
                message.from_user.username,
                message.from_user.first_name,
                bool(message.from_user.is_premium),
            )
        else:
            profile = None

        triggers = await crud.list_blocklist(session, message.chat.id)

    if await check_locks(message, cfg):
        return
    if await check_flood(message, cfg):
        return
    if await check_blocklist(message, cfg, triggers):
        return
    if await check_filters(message, cfg):
        return
    if profile is not None and await run_ml_detector(message, cfg, profile):
        return

    async with get_session() as session:
        if cfg.xp_enabled:
            await award_xp(session, message, cfg)
        await crud.bump_daily_stats(session, message.chat.id)
