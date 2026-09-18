from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from utils.premium_emoji import emoji


def confirm_cancel_kb(confirm_cb: str, cancel_cb: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"{emoji('ok')} Confirm", callback_data=confirm_cb),
                InlineKeyboardButton(text=f"{emoji('cross')} Cancel", callback_data=cancel_cb),
            ]
        ]
    )


def captcha_button_kb(chat_id: int, user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=f"{emoji('ok')} I'm not a robot", callback_data=f"cap|btn|{chat_id}|{user_id}")]]
    )


def captcha_math_kb(chat_id: int, user_id: int, options: list[int]) -> InlineKeyboardMarkup:
    row = [InlineKeyboardButton(text=str(opt), callback_data=f"cap|ans|{chat_id}|{user_id}|{opt}") for opt in options]
    # split into rows of 2
    rows = [row[i : i + 2] for i in range(0, len(row), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)
