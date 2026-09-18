from __future__ import annotations

import dataclasses
import json

import httpx

from app.config import settings

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

_SYSTEM_PROMPT = """You are a content moderation classifier for a Telegram group chat.
Classify the message into exactly one category from this list, or "clean" if
it's fine: ads_promo, dm_redirect, language, links, clean.

Respond with ONLY a compact JSON object, no prose, no markdown fences:
{"category": "<one of the categories above>", "confidence": <0-100 integer>}

confidence is how confident you are that the message belongs to that category
(for "clean", confidence is how confident you are it's NOT a violation)."""


@dataclasses.dataclass
class MLResult:
    category: str  # ads_promo | dm_redirect | language | links | clean
    confidence: int  # 0-100


async def classify_message(text: str) -> MLResult | None:
    """Returns None on any API failure so callers can fail open (don't punish
    users because the moderation API had a bad moment)."""
    if not settings.groq_api_key or not text.strip():
        return None

    payload = {
        "model": settings.groq_model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": text[:2000]},
        ],
        "temperature": 0,
        "max_tokens": 60,
    }
    headers = {"Authorization": f"Bearer {settings.groq_api_key}", "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(GROQ_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"].strip()
            content = content.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            parsed = json.loads(content)
            return MLResult(category=parsed["category"], confidence=int(parsed["confidence"]))
    except Exception:
        return None


def category_enabled(cfg, category: str) -> bool:
    return {
        "ads_promo": cfg.ml_check_ads,
        "dm_redirect": cfg.ml_check_dm_redirect,
        "language": cfg.ml_check_language,
        "links": cfg.ml_check_links,
    }.get(category, False)


CATEGORY_LABELS = {
    "ads_promo": "Ad/Promo",
    "dm_redirect": "DM Redirect",
    "language": "Language",
    "links": "Links",
}


def trust_modifier(is_premium: bool, message_count: int) -> int:
    """Reduces effective confidence for established/premium users, per spec:
    'a trust modifier that reduces suspicion for established/premium users'.
    Returns a negative number of confidence points to subtract."""
    modifier = 0
    if is_premium:
        modifier += 10
    if message_count > 500:
        modifier += 15
    elif message_count > 100:
        modifier += 8
    elif message_count > 20:
        modifier += 3
    return modifier
