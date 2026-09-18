from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from database import crud
from database.models import ChatConfig

# Small in-process cache so every message doesn't hit Postgres just to check
# locks/flood settings. Invalidated on any write. Fine for a single-process
# deployment (Render free tier); if you ever run multiple workers behind a
# shared DB, swap this for Redis or drop the cache.
#
# IMPORTANT: cached ChatConfig instances outlive the AsyncSession that loaded
# them (get_session() opens a brand new session per request). Never call
# commit()/refresh() on a cached instance against a *different* session, it
# isn't attached there and both will raise. Every writer below re-attaches
# the cached row to the current session with session.merge() before mutating.
_cache: dict[int, ChatConfig] = {}


async def get_config(session: AsyncSession, chat_id: int, chat_title: str | None = None) -> ChatConfig:
    cached = _cache.get(chat_id)
    if cached is not None:
        return cached
    cfg = await crud.get_or_create_chat_config(session, chat_id, chat_title)
    _cache[chat_id] = cfg
    return cfg


def invalidate(chat_id: int) -> None:
    _cache.pop(chat_id, None)


async def set_field(session: AsyncSession, chat_id: int, field: str, value) -> ChatConfig:
    cfg = await get_config(session, chat_id)
    if not hasattr(cfg, field):
        raise AttributeError(f"ChatConfig has no field '{field}'")
    # cfg may be a cached instance loaded by an earlier request's session.
    # merge() gives back the version of this row that belongs to *this*
    # session (fetching it fresh if needed), so the commit/refresh below
    # actually have something to act on.
    cfg = await session.merge(cfg)
    setattr(cfg, field, value)
    await session.commit()
    await session.refresh(cfg)
    _cache[chat_id] = cfg
    return cfg


async def toggle_field(session: AsyncSession, chat_id: int, field: str) -> ChatConfig:
    cfg = await get_config(session, chat_id)
    current = getattr(cfg, field)
    return await set_field(session, chat_id, field, not current)


async def bump_int_field(session: AsyncSession, chat_id: int, field: str, delta: int, min_value: int = 0, max_value: int = 999999) -> ChatConfig:
    cfg = await get_config(session, chat_id)
    current = getattr(cfg, field)
    new_value = max(min_value, min(max_value, current + delta))
    return await set_field(session, chat_id, field, new_value)


async def reset_config(session: AsyncSession, chat_id: int) -> ChatConfig:
    cfg = await crud.reset_chat_config(session, chat_id)
    invalidate(chat_id)
    _cache[chat_id] = cfg
    return cfg
