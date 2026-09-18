"""
Declarative /config panel.

Every category in the spec (Moderation, Anti-Spam, AntiRaid, CAPTCHA,
ML Detector, Greetings, Cleaning, XP, Reset) is described here as a list of
"controls" bound to a ChatConfig field. handlers/config_panel.py renders and
mutates these generically, so adding a new setting is a one-line schema
change instead of writing a new keyboard + handler for it.

Control types:
  toggle  - boolean on/off button
  adjust  - integer with -/+ buttons (respects min/max/step)
  cycle   - string enum, one button that cycles through `options`
  action  - not bound to a field; fires a named action (e.g. "decline_all",
            handled specially in config_panel.py)
  text    - not editable inline; shown as read-only info pointing at the
            command that sets it (e.g. welcome text via /setwelcome)
"""
from __future__ import annotations

from dataclasses import dataclass, field as dc_field

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from utils.premium_emoji import emoji


@dataclass
class Control:
    type: str
    field: str
    label: str
    min: int = 0
    max: int = 999999
    step: int = 1
    big_step: int | None = None  # if set, a second +/- pair using this step is shown
    options: list[str] = dc_field(default_factory=list)
    suffix: str = ""  # e.g. "h", "min", "%"
    action: str = ""  # for type="action"


@dataclass
class Category:
    key: str
    title: str
    emoji_key: str
    controls: list[Control]


CATEGORIES: list[Category] = [
    Category(
        "moderation", "Moderation", "gear",
        [
            Control("adjust", "warn_limit", "Warn limit", min=1, max=20),
            Control("cycle", "warn_action", "Warn action", options=["mute", "kick", "ban"]),
            Control("adjust", "mute_duration_hours", "Mute duration", min=0, max=8760, step=1, big_step=24, suffix="h"),
            Control("toggle", "block_channel_messages", "Block channel messages"),
        ],
    ),
    Category(
        "antispam", "Anti-Spam", "shield",
        [
            Control("adjust", "flood_limit_count", "Flood: messages", min=2, max=100),
            Control("adjust", "flood_limit_window_sec", "Flood: window", min=2, max=600, step=1, big_step=10, suffix="s"),
            Control("cycle", "flood_action", "Flood action", options=["mute", "kick", "ban"]),
            Control("adjust", "flood_mute_duration_min", "Flood mute duration", min=0, max=10080, step=5, big_step=60, suffix="min"),
            Control("toggle", "blocklist_delete", "Blocklist: delete message"),
            Control("adjust", "blocklist_mute_min", "Blocklist: mute duration", min=0, max=10080, step=5, big_step=60, suffix="min"),
            Control("toggle", "lock_links", "Lock: Links"),
            Control("toggle", "lock_stickers", "Lock: Stickers"),
            Control("toggle", "lock_gifs", "Lock: Gifs"),
            Control("toggle", "lock_media", "Lock: Media"),
            Control("toggle", "lock_forwards", "Lock: Forwards"),
            Control("toggle", "lock_bots", "Lock: Bots"),
            Control("toggle", "lock_games", "Lock: Games"),
            Control("toggle", "lock_polls", "Lock: Polls"),
        ],
    ),
    Category(
        "antiraid", "AntiRaid", "shield",
        [
            Control("cycle", "antiraid_mode", "Mode", options=["off", "kick", "ban", "mute"]),
            Control("adjust", "antiraid_join_limit", "Join limit", min=2, max=200),
            Control("adjust", "antiraid_join_window_sec", "Join window", min=5, max=600, step=5, big_step=30, suffix="s"),
            Control("adjust", "antiraid_mute_duration_hours", "Mute duration (if mode=mute)", min=0, max=8760, step=1, big_step=24, suffix="h"),
            Control("toggle", "antiraid_notice", "In-group notice"),
            Control("toggle", "join_request_protection", "Join Request Protection"),
            Control("adjust", "join_request_limit", "Join request limit", min=2, max=200),
            Control("adjust", "join_request_window_sec", "Join request window", min=5, max=600, step=5, big_step=30, suffix="s"),
            Control("action", "", "Decline all pending requests", action="decline_all_requests"),
        ],
    ),
    Category(
        "captcha", "CAPTCHA", "captcha",
        [
            Control("toggle", "captcha_enabled", "Status"),
            Control("cycle", "captcha_type", "Type", options=["button", "math"]),
        ],
    ),
    Category(
        "ml", "ML Detector", "robot",
        [
            Control("toggle", "ml_enabled", "Master switch"),
            Control("adjust", "ml_log_threshold", "Log-only threshold", min=0, max=100, step=5, suffix="%"),
            Control("adjust", "ml_delete_threshold", "Silent-delete threshold", min=0, max=100, step=5, suffix="%"),
            Control("adjust", "ml_warn_threshold", "Delete+warn threshold", min=0, max=100, step=5, suffix="%"),
            Control("adjust", "ml_mute_duration_min", "Mute duration", min=0, max=10080, step=5, big_step=60, suffix="min"),
            Control("toggle", "ml_check_ads", "Category: Ads/Promo"),
            Control("toggle", "ml_check_dm_redirect", "Category: DM Redirect"),
            Control("toggle", "ml_check_language", "Category: Language"),
            Control("toggle", "ml_check_links", "Category: Links"),
        ],
    ),
    Category(
        "greetings", "Greetings", "wave",
        [
            Control("toggle", "welcome_enabled", "Welcome message"),
            Control("text", "welcome_text", "Welcome text (use /setwelcome)"),
            Control("action", "", "Clear welcome text", action="clear_welcome"),
            Control("toggle", "goodbye_enabled", "Goodbye message"),
            Control("text", "goodbye_text", "Goodbye text (use /setgoodbye)"),
            Control("action", "", "Clear goodbye text", action="clear_goodbye"),
        ],
    ),
    Category(
        "cleaning", "Cleaning", "trash",
        [
            Control("toggle", "clean_service_messages", "Delete service messages"),
            Control("toggle", "clean_admin_commands", "Delete admin commands"),
            Control("toggle", "clean_user_commands", "Delete user commands"),
            Control("toggle", "clean_bot_replies", "Delete bot replies"),
            Control("adjust", "clean_bot_replies_delay_sec", "Bot reply delete delay", min=0, max=3600, step=5, big_step=60, suffix="s"),
        ],
    ),
    Category(
        "xp", "XP / Rank", "star",
        [
            Control("toggle", "xp_enabled", "XP system enabled"),
        ],
    ),
]

CATEGORY_BY_KEY = {c.key: c for c in CATEGORIES}


def home_keyboard() -> InlineKeyboardMarkup:
    rows = []
    row: list[InlineKeyboardButton] = []
    for cat in CATEGORIES:
        row.append(InlineKeyboardButton(text=f"{emoji(cat.emoji_key)} {cat.title}", callback_data=f"cfg|cat|{cat.key}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(text=f"{emoji('trash')} Reset Defaults", callback_data="cfg|reset|ask")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _value_label(control: Control, cfg) -> str:
    value = getattr(cfg, control.field) if control.field else None
    if control.type == "toggle":
        return f"{emoji('ok') if value else emoji('cross')} {'ON' if value else 'OFF'}"
    if control.type == "cycle":
        return str(value)
    if control.type == "adjust":
        return f"{value}{control.suffix}"
    if control.type == "text":
        return "(set)" if value else "(default)"
    return ""


def category_keyboard(cat: Category, cfg) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for control in cat.controls:
        label = f"{control.label}: {_value_label(control, cfg)}" if control.type != "action" else control.label

        if control.type == "toggle":
            rows.append([InlineKeyboardButton(text=label, callback_data=f"cfg|t|{cat.key}|{control.field}")])
        elif control.type == "cycle":
            rows.append([InlineKeyboardButton(text=label, callback_data=f"cfg|c|{cat.key}|{control.field}")])
        elif control.type == "adjust":
            rows.append([InlineKeyboardButton(text=label, callback_data="cfg|noop")])
            btn_row = [
                InlineKeyboardButton(text=f"{emoji('minus')}{control.step}", callback_data=f"cfg|d|{cat.key}|{control.field}|{control.step}"),
                InlineKeyboardButton(text=f"{emoji('plus')}{control.step}", callback_data=f"cfg|i|{cat.key}|{control.field}|{control.step}"),
            ]
            if control.big_step:
                btn_row.insert(0, InlineKeyboardButton(text=f"{emoji('minus')}{control.big_step}", callback_data=f"cfg|d|{cat.key}|{control.field}|{control.big_step}"))
                btn_row.append(InlineKeyboardButton(text=f"{emoji('plus')}{control.big_step}", callback_data=f"cfg|i|{cat.key}|{control.field}|{control.big_step}"))
            rows.append(btn_row)
        elif control.type == "action":
            rows.append([InlineKeyboardButton(text=f"{emoji('gear')} {label}", callback_data=f"cfg|a|{cat.key}|{control.action}")])
        elif control.type == "text":
            rows.append([InlineKeyboardButton(text=label, callback_data="cfg|noop")])

    rows.append([InlineKeyboardButton(text=f"{emoji('back')} Back", callback_data="cfg|home|_")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def category_text(cat: Category) -> str:
    return f"{emoji(cat.emoji_key)} <b>{cat.title}</b>\nTap a setting to adjust it."
