from __future__ import annotations

import time
from collections import defaultdict, deque

# (chat_id, user_id) -> deque of message timestamps
_events: dict[tuple[int, int], deque[float]] = defaultdict(deque)


def record_message(chat_id: int, user_id: int, window_sec: int) -> int:
    """Returns how many messages this user has sent in the trailing
    window_sec, including this one."""
    now = time.monotonic()
    key = (chat_id, user_id)
    dq = _events[key]
    dq.append(now)
    cutoff = now - window_sec
    while dq and dq[0] < cutoff:
        dq.popleft()
    return len(dq)


def reset_user(chat_id: int, user_id: int) -> None:
    _events.pop((chat_id, user_id), None)
