from __future__ import annotations

import time
from collections import defaultdict, deque

# chat_id -> deque of join timestamps (monotonic seconds)
_join_events: dict[int, deque[float]] = defaultdict(deque)
_join_request_events: dict[int, deque[float]] = defaultdict(deque)


def _record_and_count(store: dict[int, deque[float]], chat_id: int, window_sec: int) -> int:
    now = time.monotonic()
    dq = store[chat_id]
    dq.append(now)
    cutoff = now - window_sec
    while dq and dq[0] < cutoff:
        dq.popleft()
    return len(dq)


def record_join(chat_id: int, window_sec: int) -> int:
    """Returns how many joins have happened in the trailing window_sec,
    including this one."""
    return _record_and_count(_join_events, chat_id, window_sec)


def record_join_request(chat_id: int, window_sec: int) -> int:
    return _record_and_count(_join_request_events, chat_id, window_sec)


def reset_chat(chat_id: int) -> None:
    _join_events.pop(chat_id, None)
    _join_request_events.pop(chat_id, None)
