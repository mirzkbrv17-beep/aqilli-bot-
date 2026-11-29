import os
from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select, func

from bot.database import AsyncSessionLocal, User, Task, WithdrawalRequest, AutopostConfig, AutopostHistory, BotSettings
from bot.keyboards import (
    admin_panel_kb, admin_tasks_kb, admin_task_actions_kb,
    admin_requests_kb, admin_req_actions_kb, autopost_kb, back_kb
)
from bot.utils import set_setting

router = Router()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


class AddTaskState(StatesGroup):
    title = State()
    channel_link = State()
    channel_id = State()
    spins = State()


class AutopostState(StatesGroup):
    image = State()
    channel = State()
    schedule = State()


class RejectState(StatesGroup):
    note = State()


class SettingsState(StatesGroup):
    key = State()
    value = State()


# Admin panel
@router.callback_query(F.data == "admin_panel")
async def admin_panel(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    await cb.message.edit_text("⚙️ <b>Admin panel</b>", reply_markup=admin_panel_kb())
    await cb.answer()


# Statistics
@router.callback_query(F.data == "admin_stats")
async def admin_stats(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        total_users = (await session.execute(select(func.count()).select_from(User))).scalar()
        total_balance = (await session.execute(select(func.sum(User.balance)))).scalar() or 0
        total_earned = (await session.execute(select(func.sum(User.total_earned)))).scalar() or 0
        pending_wd = (await session.execute(
            select(func.count()).select_from(WithdrawalRequest).where(WithdrawalRequest.status == "pending")
        )).scalar()
        total_wd = (await session.execute(
            select(func.sum(WithdrawalRequest.amount)).where(WithdrawalRequest.status == "approved")
        )).scalar() or 0

    text = (
        f"📊 <b>Statistika</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{total_users}</b>\n"
        f"💰 Jami balanslar: <b>{total_balance:,.0f} so'm</b>\n"
        f"🎉 Jami yutganlar: <b>{total_earned:,.0f} so'm</b>\n"
        f"💳 Kutilayotgan so'rovlar: <b>{pending_wd}</b>\n"
        f"✅ To'langan jami: <b>{total_wd:,.0f} so'm</b>"
    )
    await cb.message.edit_text(text, reply_markup=back_kb("admin_panel"))
    await cb.answer()


# Users list
@router.callback_query(F.data == "admin_users")
async def admin_users(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).order_by(User.created_at.desc()).limit(20)
        )
        users = result.scalars().all()

    lines = []
    for u in users:
        name = u.full_name or u.username or str(u.id)
        lines.append(f"• {name} — {u.balance:,.0f} so'm | {u.free_spins} spin")

    text = f"👥 <b>So'nggi foydalanuvchilar ({len(users)}):</b>\n\n" + "\n".join(lines)
    await cb.message.edit_text(text, reply_markup=back_kb("admin_panel"))
    await cb.answer()


# Tasks management
@router.callback_query(F.data == "admin_tasks")
async def admin_tasks_list(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).order_by(Task.id.desc()))
        tasks = result.scalars().all()

    await cb.message.edit_text(
        f"📋 <b>Vazifalar ({len(tasks)} ta)</b>",
        reply_markup=admin_tasks_kb(tasks)
    )
    await cb.answer()


@router.callback_query(F.data == "admin_add_task")
async def add_task_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.set_state(AddTaskState.title)
    await cb.message.edit_text("📋 Vazifa nomini kiriting:", reply_markup=back_kb("admin_tasks"))
    await cb.answer()


@router.message(AddTaskState.title)
async def add_task_title(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(title=message.text)
    await state.set_state(AddTaskState.channel_link)
    await message.answer("🔗 Kanal havolasini kiriting (masalan: https://t.me/kanalnom):")


@router.message(AddTaskState.channel_link)
async def add_task_link(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(channel_link=message.text.strip())
    await state.set_state(AddTaskState.channel_id)
    await message.answer(
        "🆔 Kanal ID'sini kiriting (masalan: @kanalnom yoki -1001234567890)\n"
        "Bot shu orqali obunani tekshiradi:"
    )


@router.message(AddTaskState.channel_id)
async def add_task_channel_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(channel_id=message.text.strip())
    await state.set_state(AddTaskState.spins)
    await message.answer("🎰 Nechta spin mukofot berish? (raqam kiriting):")


@router.message(AddTaskState.spins)
async def add_task_spins(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    try:
        spins = int(message.text)
        if spins < 1:
            raise ValueError
    except ValueError:
        await message.answer("❌ Noto'g'ri! Musbat raqam kiriting.")
        return

    data = await state.get_data()
    async with AsyncSessionLocal() as session:
        task = Task(
            title=data["title"],
            channel_link=data["channel_link"],
            channel_id=data["channel_id"],
            spins_reward=spins
        )
        session.add(task)
        await session.commit()

    await state.clear()
    await message.answer(
        f"✅ Vazifa qo'shildi!\n"
        f"📋 Nom: {data['title']}\n"
        f"🔗 Havola: {data['channel_link']}\n"
        f"🎰 Spin: +{spins}"
    )


@router.callback_query(F.data.startswith("admin_task_"))
async def admin_task_detail(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    task_id = int(cb.data.split("_")[2])
    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        completions = (await session.execute(
            select(func.count()).select_from(__import__('bot.database', fromlist=['TaskCompletion']).TaskCompletion).where(
                __import__('bot.database', fromlist=['TaskCompletion']).TaskCompletion.task_id == task_id
            )
        )).scalar()

    text = (
        f"📋 <b>{task.title}</b>\n\n"
        f"🔗 {task.channel_link}\n"
        f"🆔 {task.channel_id}\n"
        f"🎰 Mukofot: +{task.spins_reward} spin\n"
        f"👥 Bajarganlar: {completions}\n"
        f"📌 Holat: {'✅ Faol' if task.is_active else '❌ Nofaol'}"
    )
    await cb.message.edit_text(text, reply_markup=admin_task_actions_kb(task_id, task.is_active))
    await cb.answer()


@router.callback_query(F.data.startswith("task_toggle_"))
async def task_toggle(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    task_id = int(cb.data.split("_")[2])
    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        task.is_active = not task.is_active
        await session.commit()
    await cb.answer(f"{'✅ Yoqildi' if task.is_active else '❌ O\'chirildi'}!")
    await admin_task_detail(cb)


@router.callback_query(F.data.startswith("task_delete_"))
async def task_delete(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    task_id = int(cb.data.split("_")[2])
    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        await session.delete(task)
        await session.commit()
    await cb.answer("🗑 Vazifa o'chirildi!")
    await admin_tasks_list(cb)


# Withdrawal requests
@router.callback_query(F.data == "admin_requests")
async def admin_requests_list(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(WithdrawalRequest).where(WithdrawalRequest.status == "pending").order_by(WithdrawalRequest.created_at)
        )
        reqs = result.scalars().all()

    if not reqs:
        await cb.message.edit_text("✅ Kutilayotgan so'rovlar yo'q!", reply_markup=back_kb("admin_panel"))
        await cb.answer()
        return

    await cb.message.edit_text(
        f"💳 <b>Kutilayotgan so'rovlar ({len(reqs)} ta):</b>",
        reply_markup=admin_requests_kb(reqs)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("admin_req_"))
async def admin_req_detail(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    req_id = int(cb.data.split("_")[2])
    async with AsyncSessionLocal() as session:
        req = await session.get(WithdrawalRequest, req_id)
        user = await session.get(User, req.user_id)

    name = user.full_name or user.username or str(user.id)
    text = (
        f"💳 <b>So'rov #{req_id}</b>\n\n"
        f"👤 {name} (ID: <code>{req.user_id}</code>)\n"
        f"💰 Summa: <b>{req.amount:,.0f} so'm</b>\n"
        f"💳 Karta: <b>{req.card_number}</b>\n"
        f"📅 Sana: {req.created_at.strftime('%d.%m.%Y %H:%M')}\n"
        f"📌 Holat: {req.status}"
    )
    await cb.message.edit_text(text, reply_markup=admin_req_actions_kb(req_id))
    await cb.answer()


@router.callback_query(F.data.startswith("req_approve_"))
async def req_approve(cb: CallbackQuery, bot: Bot):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    req_id = int(cb.data.split("_")[2])
    async with AsyncSessionLocal() as session:
        req = await session.get(WithdrawalRequest, req_id)
        if req.status != "pending":
            await cb.answer("Bu so'rov allaqachon ko'rib chiqilgan!", show_alert=True)
            return
        req.status = "approved"
        req.reviewed_at = datetime.now()
        await session.commit()
        user_id = req.user_id
        amount = req.amount
        card = req.card_number

    await cb.answer("✅ Tasdiqlandi!")
    await cb.message.edit_text(f"✅ So'rov #{req_id} tasdiqlandi!", reply_markup=back_kb("admin_requests"))

    try:
        await bot.send_message(
            user_id,
            f"✅ <b>So'rovingiz tasdiqlandi!</b>\n\n"
            f"💰 {amount:,.0f} so'm\n"
            f"💳 {card}\n\n"
            f"Pul kartangizga o'tkazildi. Rahmat!"
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("req_reject_"))
async def req_reject(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    req_id = int(cb.data.split("_")[2])
    await state.set_state(RejectState.note)
    await state.update_data(req_id=req_id)
    await cb.message.edit_text(
        f"❌ So'rov #{req_id} rad etish\n\nSabab kiriting:",
        reply_markup=back_kb("admin_requests")
    )
    await cb.answer()


@router.message(RejectState.note)
async def reject_note(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    req_id = data["req_id"]
    note = message.text

    async with AsyncSessionLocal() as session:
        req = await session.get(WithdrawalRequest, req_id)
        req.status = "rejected"
        req.admin_note = note
        req.reviewed_at = datetime.now()
        # Refund
        user = await session.get(User, req.user_id)
        user.balance += req.amount
        await session.commit()
        user_id = req.user_id
        amount = req.amount

    await state.clear()
    await message.answer(f"❌ So'rov #{req_id} rad etildi. Pul qaytarildi.")

    try:
        await bot.send_message(
            user_id,
            f"❌ <b>So'rovingiz rad etildi</b>\n\n"
            f"💰 {amount:,.0f} so'm balansingizga qaytarildi.\n"
            f"📝 Sabab: {note}"
        )
    except Exception:
        pass


# Autopost management
@router.callback_query(F.data == "admin_autopost")
async def admin_autopost(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one_or_none()

    text = (
        f"📢 <b>Autopost sozlamalari</b>\n\n"
        f"📌 Holat: {'✅ Yoqiq' if config and config.is_enabled else '❌ O\'chiq'}\n"
        f"📢 Kanal: {config.channel_username or 'Belgilanmagan'}\n"
        f"⏰ Jadval: {config.schedule_slots or 'Belgilanmagan'}\n"
        f"📸 Rasm: {'✅ Bor' if config and config.image_path else '❌ Yo\'q'}\n"
        f"📊 Har slotda: {config.posts_per_slot if config else 20} ta post"
    )
    await cb.message.edit_text(text, reply_markup=autopost_kb(config.is_enabled if config else False))
    await cb.answer()


@router.callback_query(F.data == "autopost_toggle")
async def autopost_toggle(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one()
        config.is_enabled = not config.is_enabled
        await session.commit()
        enabled = config.is_enabled

    await cb.answer(f"{'✅ Autopost yoqildi' if enabled else '❌ Autopost o\'chirildi'}!", show_alert=True)
    await admin_autopost(cb)


@router.callback_query(F.data == "autopost_image")
async def autopost_image_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.set_state(AutopostState.image)
    await cb.message.edit_text(
        "🖼 Yangi rasmni yuboring (JPG/PNG):",
        reply_markup=back_kb("admin_autopost")
    )
    await cb.answer()


@router.message(AutopostState.image, F.photo)
async def autopost_save_image(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    photo = message.photo[-1]
    file = await bot.get_file(photo.file_id)
    os.makedirs("media", exist_ok=True)
    path = f"media/autopost_{photo.file_id}.jpg"
    await bot.download_file(file.file_path, path)

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one()
        config.image_path = path
        await session.commit()

    await state.clear()
    await message.answer("✅ Rasm saqlandi!")


@router.callback_query(F.data == "autopost_channel")
async def autopost_channel_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.set_state(AutopostState.channel)
    await cb.message.edit_text(
        "📢 Kanal username'ini kiriting (masalan: @mening_kanalim):",
        reply_markup=back_kb("admin_autopost")
    )
    await cb.answer()


@router.message(AutopostState.channel)
async def autopost_save_channel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    channel = message.text.strip()
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one()
        config.channel_username = channel
        config.channel_id = channel
        await session.commit()

    await state.clear()
    await message.answer(f"✅ Kanal saqlandi: {channel}")


@router.callback_query(F.data == "autopost_schedule")
async def autopost_schedule_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.set_state(AutopostState.schedule)
    await cb.message.edit_text(
        "⏰ Jadval vaqtlarini kiriting (vergul bilan, HH:MM formatida):\n"
        "Misol: 08:00,10:00,12:00,15:00,18:00,21:00",
        reply_markup=back_kb("admin_autopost")
    )
    await cb.answer()


@router.message(AutopostState.schedule)
async def autopost_save_schedule(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    slots = message.text.strip()
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutopostConfig))
        config = result.scalar_one()
        config.schedule_slots = slots
        await session.commit()

    await state.clear()
    await message.answer(f"✅ Jadval saqlandi: {slots}")


@router.callback_query(F.data == "autopost_history")
async def autopost_history(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(AutopostHistory).order_by(AutopostHistory.created_at.desc()).limit(10)
        )
        history = result.scalars().all()

    if not history:
        await cb.message.edit_text("📜 Hali post tarixi yo'q.", reply_markup=back_kb("admin_autopost"))
        await cb.answer()
        return

    lines = []
    for h in history:
        dt = h.created_at.strftime("%d.%m %H:%M")
        lines.append(f"• {dt} | Slot: {h.slot_time} | {h.posts_sent} post")

    await cb.message.edit_text(
        "📜 <b>Autopost tarixi:</b>\n\n" + "\n".join(lines),
        reply_markup=back_kb("admin_autopost")
    )
    await cb.answer()


# Settings
@router.callback_query(F.data == "admin_settings")
async def admin_settings(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(BotSettings))
        settings = result.scalars().all()

    lines = [f"• <code>{s.key}</code>: <b>{s.value}</b>" for s in settings]
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Sozlama o'zgartirish", callback_data="setting_edit")],
        [InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin_panel")],
    ])
    await cb.message.edit_text(
        "⚙️ <b>Sozlamalar:</b>\n\n" + "\n".join(lines) + "\n\n"
        "Kalitlar:\n"
        "• min_withdrawal — minimal chiqarish\n"
        "• referral_required — kerakli referallar\n"
        "• welcome_spins — yangi foydalanuvchi spinlari",
        reply_markup=kb
    )
    await cb.answer()


@router.callback_query(F.data == "setting_edit")
async def setting_edit_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.set_state(SettingsState.key)
    await cb.message.edit_text(
        "✏️ O'zgartirmoqchi bo'lgan sozlama kalitini kiriting:\n(min_withdrawal, referral_required, welcome_spins)",
        reply_markup=back_kb("admin_settings")
    )
    await cb.answer()


@router.message(SettingsState.key)
async def setting_key(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(key=message.text.strip())
    await state.set_state(SettingsState.value)
    await message.answer("Yangi qiymatni kiriting:")


@router.message(SettingsState.value)
async def setting_value(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    key = data["key"]
    value = message.text.strip()
    await set_setting(key, value)
    await state.clear()
    await message.answer(f"✅ Sozlama yangilandi: {key} = {value}")
