from __future__ import annotations

import datetime as dt
import re

_UNIT_SECONDS = {
    "s": 1,
    "m": 60,
    "h": 3600,
    "d": 86400,
    "w": 604800,
}

_PATTERN = re.compile(r"^(\d+)([smhdw])$", re.IGNORECASE)


def parse_duration(text: str) -> dt.timedelta | None:
    """Parses '1h', '30m', '2d', '15s', '1w' -> timedelta. Returns None if the
    string isn't a recognizable duration (caller should treat that as
    'no duration given', e.g. /mute with no time arg = permanent)."""
    match = _PATTERN.match(text.strip())
    if not match:
        return None
    amount, unit = match.groups()
    return dt.timedelta(seconds=int(amount) * _UNIT_SECONDS[unit.lower()])


def format_duration(td: dt.timedelta) -> str:
    total = int(td.total_seconds())
    if total <= 0:
        return "0s"
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds and not parts:
        parts.append(f"{seconds}s")
    return " ".join(parts) if parts else "0s"
