"""
Global process config — loaded once from environment variables.

NOTE: This is NOT per-chat config. Per-chat moderation settings (warn limits,
flood thresholds, captcha type, etc.) live in Postgres and are managed via
database.models.ChatConfig / services.config_service. This file only holds
things needed to boot the process itself (bot token, DB URL, API keys).
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str
    bot_owner_ids: str = ""  # comma-separated telegram user ids, global superadmins

    database_url: str

    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"

    default_log_chat_id: int | None = None

    port: int = 8080
    webhook_base_url: str = ""  # if set, run in webhook mode; else long-polling

    @property
    def owner_ids(self) -> set[int]:
        return {int(x) for x in self.bot_owner_ids.split(",") if x.strip()}


settings = Settings()
