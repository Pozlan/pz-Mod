# pzMODbot ("MOD")

A multi-tenant Telegram group moderation bot — part of the POZZ "pz" bot
family (alongside pts-bot and Dex). Sold as source; each buyer self-hosts
their own copy with their own bot token, Render account, and Neon Postgres
database.

## Stack
Python 3.11 · aiogram 3.15 · SQLAlchemy 2.0 (async) · asyncpg (Postgres) ·
Render (free tier) — same stack as pts-bot.

## Quick start
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in BOT_TOKEN, DATABASE_URL, GROQ_API_KEY
python main.py
```
On first run, `init_db()` creates every table via `Base.metadata.create_all` —
no manual migration step for a fresh install. Add the bot to a group, give it
admin rights (ban + delete + restrict at minimum), then run `/config`.

## Multi-tenancy
Every setting lives in the `chat_config` table, one row per `chat_id`
(`database/models.py`). Nothing about a specific group's behaviour is
hardcoded — `services/config_service.py` is the only place that reads/writes
it, with a small in-process cache invalidated on write.

## The `/config` panel
Instead of hand-building a keyboard per category, every setting is declared
once in `keyboards/config_kb.py` as a `Control` (toggle / adjust / cycle /
action / text) grouped into `Category` objects. `handlers/config_panel.py`
renders and mutates these generically from a single callback-data scheme
(`cfg|<action>|...`). **To add a new setting: add one `Control` line and a
matching column on `ChatConfig` — no new handler code needed.**

## Message pipeline
Telegram delivers one update per message, and aiogram stops at the first
router whose handler matches it — so all the per-message checks (content
locks, flood control, blocklist, filters, ML detector, XP, daily stats) run
inside **one** handler: `handlers/message_pipeline.py`. Order matters and is
cheapest-first: locks → flood → blocklist → filters → ML (the only one that
costs an API call) → XP/stats. Command routers (moderation, config, etc.)
are registered before the pipeline in `app/bot.py` so `/ban` etc. never fall
through to it.

## ML Detector (v1)
`services/ml_service.py` calls Groq's chat-completions endpoint with a
classification prompt (ads/promo, DM redirect, language, links, or clean)
instead of a custom-trained model — swap the endpoint/model there if you
later train your own. Flagged messages are posted to a separate log
chat (`ChatConfig.ml_log_chat_id`, falls back to `DEFAULT_LOG_CHAT_ID`) with
the category, confidence bar, trust modifier, and action taken, mirroring
the @qModerationBot reference format.

## Antiraid / flood / captcha state
Join-rate and message-rate tracking (`services/antiraid_service.py`,
`services/flood_service.py`) and pending captcha challenges
(`services/captcha_service.py`) are kept in an in-process dict, not
Postgres — these are short rolling windows that don't need to survive a
restart, and skipping the DB round-trip keeps the hot message path fast.
If you ever run more than one worker process, swap these for Redis.

## Premium emoji
`utils/premium_emoji.py` loads custom emoji IDs from `utils/emoji_pack.json`
(gitignored) or a `PREMIUM_EMOJI_JSON` env var, falling back to plain
unicode if a buyer hasn't configured their pack yet — so a fresh install
never breaks on missing IDs. See `emoji_pack.example.json`.

## What's stubbed / left for you to extend
- `/purge` walks backward through recent message IDs (Telegram has no
  "list messages by a user" API) — bounded by a lookback window and by
  Telegram's own 48h delete limit.
- CAPTCHA restricts new members and unlocks them on success; it does not yet
  auto-kick on timeout — wire `captcha_service.all_expired()` into a
  periodic APScheduler job in `app/bot.py` if you want that.
- "Decline all pending requests" in AntiRaid config needs a stored list of
  pending join-request IDs to iterate — currently a placeholder.
- Bot-reply auto-delete (`handlers/cleaning.maybe_clean_bot_reply`) is
  implemented but only wired into the pipeline example — apply it to
  individual handler replies where you want that behavior.
- No Alembic migration has been generated yet (`alembic/` folder is empty) —
  needed once you ship a schema change to buyers who already have data.

## Layout
```
app/            bot.py (dispatcher + router wiring), config.py (env settings)
database/       models.py (schema), engine.py, crud.py
services/       permissions, config_service, moderation_service, flood/antiraid/captcha state, ml_service
keyboards/      common_kb.py, config_kb.py (declarative /config schema)
handlers/       one module per feature area + message_pipeline.py (catch-all)
middlewares/    cleaning_middleware.py (auto-delete commands)
utils/          time_parse, text_vars, premium_emoji, target_resolution
```
