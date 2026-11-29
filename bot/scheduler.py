import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from aiogram import Bot

from bot.database import AsyncSessionLocal, AutopostConfig, AutopostHistory
from bot.utils import generate_demo_post

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")


async def send_autopost_slot(bot: Bot, slot_time: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one_or_none()

        if not config or not config.is_enabled:
            return
        if not config.channel_id:
            logger.warning("Autopost: kanal belgilanmagan")
            return

        sent = 0
        for i in range(config.posts_per_slot):
            try:
                caption = generate_demo_post(i)
                if config.image_path:
                    try:
                        with open(config.image_path, "rb") as f:
                            await bot.send_photo(
                                chat_id=config.channel_id,
                                photo=f,
                                caption=caption,
                                parse_mode="HTML"
                            )
                    except Exception:
                        await bot.send_message(config.channel_id, caption, parse_mode="HTML")
                else:
                    await bot.send_message(config.channel_id, caption, parse_mode="HTML")
                sent += 1
            except Exception as e:
                logger.error(f"Autopost error at index {i}: {e}")

        # Save history
        session.add(AutopostHistory(
            channel_id=config.channel_id,
            slot_time=slot_time,
            posts_sent=sent
        ))
        await session.commit()
        logger.info(f"Autopost: {sent} ta post yuborildi ({slot_time})")


async def setup_autopost_jobs(bot: Bot):
    """Load schedule from DB and set up cron jobs."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one_or_none()

    if not config:
        return

    slots = [s.strip() for s in config.schedule_slots.split(",") if s.strip()]
    for slot in slots:
        try:
            hour, minute = slot.split(":")
            scheduler.add_job(
                send_autopost_slot,
                CronTrigger(hour=int(hour), minute=int(minute), timezone="Asia/Tashkent"),
                args=[bot, slot],
                id=f"autopost_{slot}",
                replace_existing=True
            )
            logger.info(f"Scheduled autopost at {slot}")
        except Exception as e:
            logger.error(f"Schedule error for slot {slot}: {e}")


async def start_scheduler(bot: Bot):
    await setup_autopost_jobs(bot)
    scheduler.start()
    logger.info("Scheduler started")
