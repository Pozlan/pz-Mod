from __future__ import annotations

import datetime as dt

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import (
    BlocklistEntry,
    ChatConfig,
    DailyStats,
    FilterEntry,
    Note,
    UserChatProfile,
    Warning,
    XPEntry,
)


# --- ChatConfig -------------------------------------------------------------
async def get_or_create_chat_config(session: AsyncSession, chat_id: int, chat_title: str | None = None) -> ChatConfig:
    cfg = await session.get(ChatConfig, chat_id)
    if cfg is None:
        cfg = ChatConfig(chat_id=chat_id, chat_title=chat_title)
        session.add(cfg)
        await session.commit()
        await session.refresh(cfg)
    elif chat_title and cfg.chat_title != chat_title:
        cfg.chat_title = chat_title
        await session.commit()
    return cfg


async def reset_chat_config(session: AsyncSession, chat_id: int) -> ChatConfig:
    """/config -> Reset Defaults. Deletes the row and recreates it with
    column defaults, rather than manually resetting every field."""
    cfg = await session.get(ChatConfig, chat_id)
    if cfg is not None:
        await session.delete(cfg)
        await session.commit()
    return await get_or_create_chat_config(session, chat_id)


# --- Warnings ----------------------------------------------------------------
async def add_warning(session: AsyncSession, chat_id: int, user_id: int, issued_by: int, reason: str | None) -> Warning:
    w = Warning(chat_id=chat_id, user_id=user_id, issued_by=issued_by, reason=reason)
    session.add(w)
    await session.commit()
    await session.refresh(w)
    return w


async def get_active_warnings(session: AsyncSession, chat_id: int, user_id: int) -> list[Warning]:
    stmt = (
        select(Warning)
        .where(Warning.chat_id == chat_id, Warning.user_id == user_id, Warning.removed.is_(False))
        .order_by(Warning.created_at)
    )
    return list((await session.execute(stmt)).scalars().all())


async def remove_warning(session: AsyncSession, warning_id: int) -> None:
    await session.execute(update(Warning).where(Warning.id == warning_id).values(removed=True))
    await session.commit()


async def remove_last_warning(session: AsyncSession, chat_id: int, user_id: int) -> bool:
    """/unwarn — removes the most recent active warning. Returns False if none."""
    active = await get_active_warnings(session, chat_id, user_id)
    if not active:
        return False
    await remove_warning(session, active[-1].id)
    return True


# --- Blocklist / Filters / Notes ---------------------------------------------
async def list_blocklist(session: AsyncSession, chat_id: int) -> list[str]:
    stmt = select(BlocklistEntry.trigger).where(BlocklistEntry.chat_id == chat_id)
    return list((await session.execute(stmt)).scalars().all())


async def add_blocklist_entry(session: AsyncSession, chat_id: int, trigger: str) -> None:
    session.add(BlocklistEntry(chat_id=chat_id, trigger=trigger.lower()))
    await session.commit()


async def remove_blocklist_entry(session: AsyncSession, chat_id: int, trigger: str) -> bool:
    stmt = select(BlocklistEntry).where(BlocklistEntry.chat_id == chat_id, BlocklistEntry.trigger == trigger.lower())
    entry = (await session.execute(stmt)).scalar_one_or_none()
    if entry is None:
        return False
    await session.delete(entry)
    await session.commit()
    return True


async def list_filters(session: AsyncSession, chat_id: int) -> list[FilterEntry]:
    stmt = select(FilterEntry).where(FilterEntry.chat_id == chat_id)
    return list((await session.execute(stmt)).scalars().all())


async def add_filter(session: AsyncSession, chat_id: int, trigger: str, response: str) -> None:
    session.add(FilterEntry(chat_id=chat_id, trigger=trigger.lower(), response=response))
    await session.commit()


async def remove_filter(session: AsyncSession, chat_id: int, trigger: str) -> bool:
    stmt = select(FilterEntry).where(FilterEntry.chat_id == chat_id, FilterEntry.trigger == trigger.lower())
    entry = (await session.execute(stmt)).scalar_one_or_none()
    if entry is None:
        return False
    await session.delete(entry)
    await session.commit()
    return True


async def save_note(session: AsyncSession, chat_id: int, name: str, content: str) -> None:
    stmt = select(Note).where(Note.chat_id == chat_id, Note.name == name.lower())
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing:
        existing.content = content
    else:
        session.add(Note(chat_id=chat_id, name=name.lower(), content=content))
    await session.commit()


async def get_note(session: AsyncSession, chat_id: int, name: str) -> Note | None:
    stmt = select(Note).where(Note.chat_id == chat_id, Note.name == name.lower())
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_notes(session: AsyncSession, chat_id: int) -> list[Note]:
    stmt = select(Note).where(Note.chat_id == chat_id).order_by(Note.name)
    return list((await session.execute(stmt)).scalars().all())


async def clear_note(session: AsyncSession, chat_id: int, name: str) -> bool:
    note = await get_note(session, chat_id, name)
    if note is None:
        return False
    await session.delete(note)
    await session.commit()
    return True


# --- XP ------------------------------------------------------------------
async def get_xp_entry(session: AsyncSession, chat_id: int, user_id: int) -> XPEntry:
    entry = await session.get(XPEntry, {"chat_id": chat_id, "user_id": user_id})
    if entry is None:
        entry = XPEntry(chat_id=chat_id, user_id=user_id, xp=0)
        session.add(entry)
        await session.commit()
        await session.refresh(entry)
    return entry


async def add_xp(session: AsyncSession, chat_id: int, user_id: int, amount: int) -> XPEntry:
    entry = await get_xp_entry(session, chat_id, user_id)
    entry.xp += amount
    entry.last_message_date = dt.date.today()
    await session.commit()
    await session.refresh(entry)
    return entry


async def set_xp(session: AsyncSession, chat_id: int, user_id: int, amount: int) -> XPEntry:
    entry = await get_xp_entry(session, chat_id, user_id)
    entry.xp = amount
    await session.commit()
    await session.refresh(entry)
    return entry


async def top_xp(session: AsyncSession, chat_id: int, limit: int = 10) -> list[XPEntry]:
    stmt = select(XPEntry).where(XPEntry.chat_id == chat_id).order_by(XPEntry.xp.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())


async def get_rank(session: AsyncSession, chat_id: int, user_id: int) -> tuple[int, int]:
    """Returns (rank_position, total_xp) — rank_position is 1-indexed."""
    entry = await get_xp_entry(session, chat_id, user_id)
    stmt = select(XPEntry).where(XPEntry.chat_id == chat_id, XPEntry.xp > entry.xp)
    higher = (await session.execute(stmt)).scalars().all()
    return len(higher) + 1, entry.xp


# --- Stats -----------------------------------------------------------------
async def bump_daily_stats(session: AsyncSession, chat_id: int) -> None:
    today = dt.date.today()
    row = await session.get(DailyStats, {"chat_id": chat_id, "date": today})
    if row is None:
        row = DailyStats(chat_id=chat_id, date=today, message_count=1)
        session.add(row)
    else:
        row.message_count += 1
    await session.commit()


async def get_today_stats(session: AsyncSession, chat_id: int) -> int:
    row = await session.get(DailyStats, {"chat_id": chat_id, "date": dt.date.today()})
    return row.message_count if row else 0


# --- User profile / trust ---------------------------------------------------
async def touch_user_profile(
    session: AsyncSession,
    chat_id: int,
    user_id: int,
    username: str | None,
    first_name: str | None,
    is_premium: bool,
) -> UserChatProfile:
    profile = await session.get(UserChatProfile, {"chat_id": chat_id, "user_id": user_id})
    if profile is None:
        profile = UserChatProfile(
            chat_id=chat_id,
            user_id=user_id,
            username=username,
            first_name=first_name,
            is_premium=is_premium,
            message_count=1,
        )
        session.add(profile)
    else:
        profile.username = username
        profile.first_name = first_name
        profile.is_premium = is_premium
        profile.message_count += 1
    await session.commit()
    await session.refresh(profile)
    return profile
