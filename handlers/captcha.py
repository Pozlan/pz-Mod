from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, ChatPermissions, Message, User

from database.models import ChatConfig
from services import captcha_service
from utils.premium_emoji import emoji

router = Router(name="captcha")

RESTRICTED = ChatPermissions(can_send_messages=False)


async def issue_captcha(message: Message, cfg: ChatConfig, user: User) -> None:
    if not cfg.captcha_enabled:
        return
    try:
        await message.bot.restrict_chat_member(message.chat.id, user.id, permissions=RESTRICTED)
    except TelegramBadRequest:
        pass

    if cfg.captcha_type == "math":
        from keyboards.common_kb import captcha_math_kb

        prompt, answer, options = captcha_service.make_math_challenge()
        sent = await message.answer(
            f"{emoji('captcha')} {user.first_name}, solve to unlock chat: <b>{prompt}</b>",
            reply_markup=captcha_math_kb(message.chat.id, user.id, options),
        )
        captcha_service.add_pending(message.chat.id, user.id, sent.message_id, "math", answer=answer)
    else:
        from keyboards.common_kb import captcha_button_kb

        sent = await message.answer(
            f"{emoji('captcha')} {user.first_name}, tap the button below to unlock chat.",
            reply_markup=captcha_button_kb(message.chat.id, user.id),
        )
        captcha_service.add_pending(message.chat.id, user.id, sent.message_id, "button")


async def _unlock(bot, chat_id: int, user_id: int) -> None:
    full = ChatPermissions(
        can_send_messages=True, can_send_photos=True, can_send_videos=True, can_send_other_messages=True
    )
    try:
        await bot.restrict_chat_member(chat_id, user_id, permissions=full)
    except TelegramBadRequest:
        pass


@router.callback_query(F.data.startswith("cap|btn|"))
async def cb_captcha_button(callback: CallbackQuery) -> None:
    _, _, chat_id_s, user_id_s = callback.data.split("|")
    chat_id, user_id = int(chat_id_s), int(user_id_s)
    if callback.from_user.id != user_id:
        await callback.answer("This verification isn't for you.", show_alert=True)
        return
    pending = captcha_service.get_pending(chat_id, user_id)
    if pending is None:
        await callback.answer("Verification expired — ask an admin to /unmute you.", show_alert=True)
        return
    captcha_service.clear_pending(chat_id, user_id)
    await _unlock(callback.bot, chat_id, user_id)
    await callback.message.edit_text(f"{emoji('ok')} Verified — welcome!")
    await callback.answer()


@router.callback_query(F.data.startswith("cap|ans|"))
async def cb_captcha_answer(callback: CallbackQuery) -> None:
    _, _, chat_id_s, user_id_s, answer_s = callback.data.split("|")
    chat_id, user_id = int(chat_id_s), int(user_id_s)
    if callback.from_user.id != user_id:
        await callback.answer("This verification isn't for you.", show_alert=True)
        return
    pending = captcha_service.get_pending(chat_id, user_id)
    if pending is None:
        await callback.answer("Verification expired — ask an admin to /unmute you.", show_alert=True)
        return
    if int(answer_s) != pending.answer:
        await callback.answer("Wrong answer, try again.", show_alert=True)
        return
    captcha_service.clear_pending(chat_id, user_id)
    await _unlock(callback.bot, chat_id, user_id)
    await callback.message.edit_text(f"{emoji('ok')} Verified — welcome!")
    await callback.answer()
