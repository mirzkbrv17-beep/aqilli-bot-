from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery
from sqlalchemy import select

from bot.database import AsyncSessionLocal, Task, TaskCompletion, User
from bot.keyboards import tasks_list_kb, back_kb
from bot.utils import check_channel_subscription

router = Router()


@router.callback_query(F.data == "tasks_list")
async def show_tasks(cb: CallbackQuery):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).where(Task.is_active == True))
        tasks = result.scalars().all()

        done_result = await session.execute(
            select(TaskCompletion.task_id).where(TaskCompletion.user_id == cb.from_user.id)
        )
        completed_ids = [r[0] for r in done_result.all()]

    if not tasks:
        await cb.message.edit_text("📋 Hozircha faol vazifalar yo'q.", reply_markup=back_kb())
        await cb.answer()
        return

    text = (
        "📋 <b>Vazifalar</b>\n\n"
        "Kanallarga obuna bo'ling va bepul spinlar oling!\n"
        "✅ — bajarilgan  🔘 — bajarilmagan"
    )
    await cb.message.edit_text(text, reply_markup=tasks_list_kb(tasks, completed_ids))
    await cb.answer()


@router.callback_query(F.data.startswith("task_do_"))
async def do_task(cb: CallbackQuery, bot: Bot):
    task_id = int(cb.data.split("_")[2])

    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        if not task or not task.is_active:
            await cb.answer("Bu vazifa faol emas!", show_alert=True)
            return

        # Check if already done
        done = await session.execute(
            select(TaskCompletion).where(
                TaskCompletion.user_id == cb.from_user.id,
                TaskCompletion.task_id == task_id
            )
        )
        if done.scalar_one_or_none():
            await cb.answer("Bu vazifani allaqachon bajardingiz!", show_alert=True)
            return

        # Check subscription
        channel_id = task.channel_id or task.channel_link
        is_subscribed = await check_channel_subscription(bot, cb.from_user.id, channel_id)

        if not is_subscribed:
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📢 Kanalga o'tish", url=task.channel_link)],
                [InlineKeyboardButton(text="✅ Tekshirish", callback_data=f"task_do_{task_id}")],
                [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="tasks_list")],
            ])
            await cb.message.edit_text(
                f"📢 <b>{task.title}</b>\n\n"
                f"Bu vazifani bajarish uchun kanalga obuna bo'ling!\n"
                f"🎁 Mukofot: <b>+{task.spins_reward} spin</b>",
                reply_markup=kb
            )
            await cb.answer("Avval kanalga obuna bo'ling!", show_alert=True)
            return

        # Mark as done and reward
        user = await session.get(User, cb.from_user.id)
        user.free_spins += task.spins_reward
        session.add(TaskCompletion(user_id=cb.from_user.id, task_id=task_id))
        await session.commit()

    await cb.answer(f"🎉 Vazifa bajarildi! +{task.spins_reward} spin oldingiz!", show_alert=True)

    # Refresh tasks
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).where(Task.is_active == True))
        tasks = result.scalars().all()
        done_result = await session.execute(
            select(TaskCompletion.task_id).where(TaskCompletion.user_id == cb.from_user.id)
        )
        completed_ids = [r[0] for r in done_result.all()]

    await cb.message.edit_text(
        "📋 <b>Vazifalar</b>\n\n✅ Bajarildi! Davom eting:",
        reply_markup=tasks_list_kb(tasks, completed_ids)
    )


@router.callback_query(F.data.startswith("task_done_"))
async def task_already_done(cb: CallbackQuery):
    await cb.answer("Bu vazifani allaqachon bajardingiz! ✅", show_alert=True)
