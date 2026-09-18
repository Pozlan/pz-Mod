from __future__ import annotations

from aiogram.types import Chat, User
from aiogram.utils.text_decorations import html_decoration as hd

SUPPORTED_VARS = ["{mention}", "{first}", "{username}", "{chat}", "{id}"]


def render_template(template: str, user: User, chat: Chat) -> str:
    """Substitutes {mention} {first} {username} {chat} {id} in welcome/goodbye
    text. {mention} produces an HTML mention link so it pings even if the
    user has no @username."""
    mention = hd.link(user.first_name, f"tg://user?id={user.id}")
    username = f"@{user.username}" if user.username else user.first_name
    return (
        template.replace("{mention}", mention)
        .replace("{first}", hd.quote(user.first_name or ""))
        .replace("{username}", hd.quote(username))
        .replace("{chat}", hd.quote(chat.title or ""))
        .replace("{id}", str(user.id))
    )
