"""
Entrypoint. Long-polling by default — simplest setup for buyers self-hosting
on Render's free tier as a Background Worker (no public URL needed).

If you deploy as a Render Web Service instead (e.g. to use the free tier's
"web" plan type, which needs an open port), set WEBHOOK_BASE_URL and extend
app/bot.py with an aiohttp webhook handler bound to $PORT — polling is left
as the default here because it needs zero extra infra.
"""
from app.bot import run_polling
import asyncio

if __name__ == "__main__":
    asyncio.run(run_polling())
