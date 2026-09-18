from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# ChatConfig — THE multi-tenancy table. Every group the bot is added to gets
# exactly one row here, keyed by chat_id. Every setting in /config reads and
# writes this row. Nothing about a group's behaviour should ever be a
# hardcoded constant in code — if it varies per group, it lives here.
# ---------------------------------------------------------------------------
class ChatConfig(Base):
    __tablename__ = "chat_config"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    chat_title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # --- 1. Moderation ---
    warn_limit: Mapped[int] = mapped_column(Integer, default=3)
    warn_action: Mapped[str] = mapped_column(String(16), default="mute")  # mute | kick | ban
    mute_duration_hours: Mapped[int] = mapped_column(Integer, default=168)
    block_channel_messages: Mapped[bool] = mapped_column(Boolean, default=False)

    # --- 2. Anti-Spam ---
    flood_limit_count: Mapped[int] = mapped_column(Integer, default=8)
    flood_limit_window_sec: Mapped[int] = mapped_column(Integer, default=10)
    flood_action: Mapped[str] = mapped_column(String(16), default="mute")
    flood_mute_duration_min: Mapped[int] = mapped_column(Integer, default=10)

    blocklist_delete: Mapped[bool] = mapped_column(Boolean, default=True)
    blocklist_mute_min: Mapped[int] = mapped_column(Integer, default=60)

    lock_links: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_stickers: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_gifs: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_media: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_forwards: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_bots: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_games: Mapped[bool] = mapped_column(Boolean, default=False)
    lock_polls: Mapped[bool] = mapped_column(Boolean, default=False)

    # --- 3. AntiRaid ---
    antiraid_mode: Mapped[str] = mapped_column(String(16), default="off")  # off|kick|ban|mute
    antiraid_join_limit: Mapped[int] = mapped_column(Integer, default=10)
    antiraid_join_window_sec: Mapped[int] = mapped_column(Integer, default=30)
    antiraid_mute_duration_hours: Mapped[int] = mapped_column(Integer, default=24)
    antiraid_notice: Mapped[bool] = mapped_column(Boolean, default=True)

    join_request_protection: Mapped[bool] = mapped_column(Boolean, default=False)
    join_request_limit: Mapped[int] = mapped_column(Integer, default=10)
    join_request_window_sec: Mapped[int] = mapped_column(Integer, default=60)

    # --- 4. CAPTCHA ---
    captcha_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    captcha_type: Mapped[str] = mapped_column(String(16), default="button")  # button|math

    # --- 5. ML Detector ---
    ml_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    ml_log_threshold: Mapped[int] = mapped_column(Integer, default=40)
    ml_delete_threshold: Mapped[int] = mapped_column(Integer, default=55)
    ml_warn_threshold: Mapped[int] = mapped_column(Integer, default=80)
    ml_mute_duration_min: Mapped[int] = mapped_column(Integer, default=60)
    ml_check_ads: Mapped[bool] = mapped_column(Boolean, default=True)
    ml_check_dm_redirect: Mapped[bool] = mapped_column(Boolean, default=True)
    ml_check_language: Mapped[bool] = mapped_column(Boolean, default=True)
    ml_check_links: Mapped[bool] = mapped_column(Boolean, default=True)
    ml_log_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    # --- 6. Greetings ---
    welcome_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    welcome_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    goodbye_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    goodbye_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # --- 7. Cleaning ---
    clean_service_messages: Mapped[bool] = mapped_column(Boolean, default=False)
    clean_admin_commands: Mapped[bool] = mapped_column(Boolean, default=False)
    clean_user_commands: Mapped[bool] = mapped_column(Boolean, default=False)
    clean_bot_replies: Mapped[bool] = mapped_column(Boolean, default=False)
    clean_bot_replies_delay_sec: Mapped[int] = mapped_column(Integer, default=30)

    # --- 8. XP / Rank ---
    xp_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    # --- Rules ---
    rules_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# ---------------------------------------------------------------------------
# Per-user, per-chat records
# ---------------------------------------------------------------------------
class Warning(Base):
    __tablename__ = "warning"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    issued_by: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    removed: Mapped[bool] = mapped_column(Boolean, default=False)


class BlocklistEntry(Base):
    __tablename__ = "blocklist_entry"
    __table_args__ = (UniqueConstraint("chat_id", "trigger", name="uq_blocklist_chat_trigger"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    trigger: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FilterEntry(Base):
    __tablename__ = "filter_entry"
    __table_args__ = (UniqueConstraint("chat_id", "trigger", name="uq_filter_chat_trigger"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    trigger: Mapped[str] = mapped_column(String(255))
    response: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Note(Base):
    __tablename__ = "note"
    __table_args__ = (UniqueConstraint("chat_id", "name", name="uq_note_chat_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    name: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class XPEntry(Base):
    __tablename__ = "xp_entry"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    last_message_date: Mapped[dt.date | None] = mapped_column(Date, nullable=True)


class DailyStats(Base):
    """Backs /stats — deliberately just a per-day message counter, not analytics."""

    __tablename__ = "daily_stats"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    message_count: Mapped[int] = mapped_column(Integer, default=0)


class UserChatProfile(Base):
    """Lightweight per-user-per-chat tracking used for the ML detector's
    'trust modifier' (established/premium users are harder to falsely flag)
    and for things like /info."""

    __tablename__ = "user_chat_profile"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False)
    joined_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    message_count: Mapped[int] = mapped_column(Integer, default=0)
