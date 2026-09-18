from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message

from database.engine import get_session
from handlers.cleaning import command_name, maybe_clean_command_message
from services import config_service


class CleaningMiddleware(BaseMiddleware):
    """Registered as an OUTER middleware on the message observer so it wraps
    every handler call (command routers included). After the wrapped handler
    finishes, it deletes the triggering /command message if the chat has the
    matching cleaning toggle on. Runs after, not before, so the command still
    executes normally first."""

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        result = await handler(event, data)

        if event.chat and event.chat.type != "private" and command_name(event) is not None:
            async with get_session() as session:
                cfg = await config_service.get_config(session, event.chat.id, event.chat.title)
            await maybe_clean_command_message(event, cfg)

        return result
