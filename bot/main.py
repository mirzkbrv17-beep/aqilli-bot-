import asyncio
import logging
import os
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from dotenv import load_dotenv

from bot.database import init_db
from bot.handlers import start, admin, tasks, referrals, withdrawal
from bot.scheduler import start_scheduler
from bot.webhook import create_app

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBHOOK_URL = os.getenv("WEBHOOK_URL")  # e.g. https://yourapp.onrender.com


async def main():
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    # Register routers
    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(tasks.router)
    dp.include_router(referrals.router)
    dp.include_router(withdrawal.router)

    await init_db()
    await start_scheduler(bot)

    if WEBHOOK_URL:
        # Webhook mode for Render
        app = create_app(bot, dp)
        import uvicorn
        config = uvicorn.Config(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
        server = uvicorn.Server(config)
        await bot.set_webhook(f"{WEBHOOK_URL}/webhook")
        logger.info(f"Webhook set to {WEBHOOK_URL}/webhook")
        await server.serve()
    else:
        # Polling mode for local dev
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
