from __future__ import annotations

from aiogram.types import Message, User


async def resolve_target(message: Message) -> tuple[User | None, str]:
    """Returns (target_user, remaining_text). remaining_text is whatever's
    left of the command after the target is consumed — e.g. the mute
    duration, or a warn reason.

    Supports both styles:
      - reply to the user's message: /ban  or  /warn spamming
      - inline mention: /ban @username  or  /warn @username spamming
    Note: resolving a bare numeric user ID requires the bot to have seen that
    user before (Telegram gives no username->ID lookup without it) — for a
    fresh install, replying to a message is the most reliable path.
    """
    args = message.text.split(maxsplit=1)
    rest = args[1] if len(args) > 1 else ""

    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user, rest.strip()

    if rest:
        parts = rest.split(maxsplit=1)
        first, remainder = parts[0], (parts[1] if len(parts) > 1 else "")
        if first.startswith("@"):
            # Bot API has no direct @username -> User lookup without prior
            # contact; rely on message entities (text_mention) when present.
            for entity in message.entities or []:
                if entity.type == "text_mention" and entity.user:
                    return entity.user, remainder.strip()
            return None, remainder.strip()  # caller should report "user not found"
        if first.isdigit():
            # We only have the ID, not a full User object — caller must
            # handle user_id-only flows (most actions only need the ID).
            return None, remainder.strip()

    return None, rest.strip()


def extract_target_user_id(message: Message) -> int | None:
    """Cheaper variant when you only need the numeric ID (works for the
    digit-argument case that resolve_target() can't turn into a User)."""
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user.id
    args = message.text.split(maxsplit=1)
    if len(args) > 1:
        first = args[1].split(maxsplit=1)[0]
        if first.isdigit():
            return int(first)
        for entity in message.entities or []:
            if entity.type == "text_mention" and entity.user:
                return entity.user.id
    return None
