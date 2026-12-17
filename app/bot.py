from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import settings
from database.engine import init_db
from handlers import (
    admin_notes,
    antiraid,
    blocklist,
    captcha,
    config_panel,
    errors,
    filters as filters_handler,
    greetings,
    message_pipeline,
    misc,
    moderation,
    xp,
)
from middlewares.cleaning_middleware import CleaningMiddleware

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pzmodbot")


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    # Outer middleware wraps every message handler call — see its docstring
    # for why command auto-cleanup lives here instead of in each handler.
    dp.message.outer_middleware(CleaningMiddleware())

    # Registration order matters: specific command/event routers first, the
    # message_pipeline catch-all LAST. aiogram stops at the first router
    # whose handler matches an update, so if the catch-all were registered
    # earlier it would swallow every message before /ban, /config etc. got a
    # chance to match.
    dp.include_router(errors.router)
    dp.include_router(moderation.router)
    dp.include_router(config_panel.router)
    dp.include_router(admin_notes.router)
    dp.include_router(blocklist.router)
    dp.include_router(filters_handler.router)
    dp.include_router(xp.router)
    dp.include_router(greetings.router)
    dp.include_router(antiraid.router)
    dp.include_router(captcha.router)
    dp.include_router(misc.router)
    dp.include_router(message_pipeline.router)  # catch-all, must stay last

    return dp


async def run_polling() -> None:
    await init_db()
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = build_dispatcher()
    logger.info("pzMODbot starting (long polling)…")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(run_polling())
