from __future__ import annotations

import dataclasses
import random
import time

CAPTCHA_TIMEOUT_SEC = 120


@dataclasses.dataclass
class PendingCaptcha:
    chat_id: int
    user_id: int
    prompt_message_id: int
    captcha_type: str  # button | math
    answer: int | None  # only for math
    options: list[int] | None  # multiple choice options shown for math
    deadline: float  # time.monotonic()


# (chat_id, user_id) -> PendingCaptcha
_pending: dict[tuple[int, int], PendingCaptcha] = {}


def make_math_challenge() -> tuple[str, int, list[int]]:
    a, b = random.randint(1, 9), random.randint(1, 9)
    answer = a + b
    options = {answer}
    while len(options) < 4:
        options.add(random.randint(2, 18))
    opts = list(options)
    random.shuffle(opts)
    return f"{a} + {b} = ?", answer, opts


def add_pending(chat_id: int, user_id: int, prompt_message_id: int, captcha_type: str, answer: int | None = None, options: list[int] | None = None) -> None:
    _pending[(chat_id, user_id)] = PendingCaptcha(
        chat_id=chat_id,
        user_id=user_id,
        prompt_message_id=prompt_message_id,
        captcha_type=captcha_type,
        answer=answer,
        options=options,
        deadline=time.monotonic() + CAPTCHA_TIMEOUT_SEC,
    )


def get_pending(chat_id: int, user_id: int) -> PendingCaptcha | None:
    return _pending.get((chat_id, user_id))


def clear_pending(chat_id: int, user_id: int) -> None:
    _pending.pop((chat_id, user_id), None)


def all_expired() -> list[PendingCaptcha]:
    now = time.monotonic()
    return [p for p in _pending.values() if p.deadline < now]
