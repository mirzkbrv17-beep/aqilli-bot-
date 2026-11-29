import os
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select, func

from bot.database import AsyncSessionLocal, User, WithdrawalRequest
from bot.keyboards import back_kb
from bot.utils import get_setting, count_valid_referrals

router = Router()
ADMIN_ID = os.getenv("ADMIN_ID", "0")


class WithdrawState(StatesGroup):
    waiting_amount = State()
    waiting_card = State()


@router.callback_query(F.data == "withdraw")
async def withdraw_start(cb: CallbackQuery, state: FSMContext):
    async with AsyncSessionLocal() as session:
        user = await session.get(User, cb.from_user.id)

    ref_required = int(await get_setting("referral_required", "10"))
    ref_count = await count_valid_referrals(cb.from_user.id)

    if ref_count < ref_required:
        await cb.message.edit_text(
            f"❌ <b>Pul chiqarish uchun shart:</b>\n\n"
            f"👥 Kamida <b>{ref_required} ta</b> do'st taklif qilish kerak\n"
            f"Sizda: <b>{ref_count} ta</b>\n\n"
            f"Ko'proq do'st taklif qiling! 🚀",
            reply_markup=back_kb()
        )
        await cb.answer()
        return

    min_wd = int(await get_setting("min_withdrawal", "10000"))

    if user.balance < min_wd:
        await cb.message.edit_text(
            f"❌ <b>Balans yetarli emas!</b>\n\n"
            f"Minimal chiqarish: <b>{min_wd:,} so'm</b>\n"
            f"Sizning balansingiz: <b>{user.balance:,.0f} so'm</b>",
            reply_markup=back_kb()
        )
        await cb.answer()
        return

    await state.set_state(WithdrawState.waiting_amount)
    await state.update_data(user_balance=user.balance, min_wd=min_wd)

    await cb.message.edit_text(
        f"💳 <b>Pul chiqarish</b>\n\n"
        f"💰 Balansingiz: <b>{user.balance:,.0f} so'm</b>\n"
        f"📌 Minimal: <b>{min_wd:,} so'm</b>\n\n"
        f"Chiqarmoqchi bo'lgan summani kiriting:",
        reply_markup=back_kb()
    )
    await cb.answer()


@router.message(WithdrawState.waiting_amount)
async def withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(" ", "").replace(",", ""))
    except ValueError:
        await message.answer("❌ Noto'g'ri summa! Raqam kiriting.")
        return

    data = await state.get_data()
    min_wd = data.get("min_wd", 10000)
    user_balance = data.get("user_balance", 0)

    if amount < min_wd:
        await message.answer(f"❌ Minimal summa: {min_wd:,} so'm")
        return
    if amount > user_balance:
        await message.answer(f"❌ Balansingiz yetarli emas! Mavjud: {user_balance:,.0f} so'm")
        return

    await state.update_data(amount=amount)
    await state.set_state(WithdrawState.waiting_card)
    await message.answer(
        f"✅ Summa: <b>{amount:,.0f} so'm</b>\n\n"
        f"Karta raqamingizni kiriting (16 ta raqam):",
        reply_markup=back_kb()
    )


@router.message(WithdrawState.waiting_card)
async def withdraw_card(message: Message, state: FSMContext, bot: Bot):
    card = message.text.replace(" ", "").replace("-", "")
    if not card.isdigit() or len(card) < 16:
        await message.answer("❌ Noto'g'ri karta raqami! 16 ta raqam kiriting.")
        return

    data = await state.get_data()
    amount = data.get("amount")

    # Mask card for display
    masked = f"{card[:4]} **** **** {card[-4:]}"

    async with AsyncSessionLocal() as session:
        user = await session.get(User, message.from_user.id)
        if user.balance < amount:
            await message.answer("❌ Balans o'zgardi, qayta urinib ko'ring.")
            await state.clear()
            return

        user.balance -= amount
        req = WithdrawalRequest(user_id=message.from_user.id, amount=amount, card_number=masked)
        session.add(req)
        await session.commit()
        req_id = req.id

    await state.clear()
    await message.answer(
        f"✅ <b>So'rov yuborildi!</b>\n\n"
        f"💰 Summa: <b>{amount:,.0f} so'm</b>\n"
        f"💳 Karta: <b>{masked}</b>\n"
        f"🔖 So'rov #: <b>{req_id}</b>\n\n"
        f"Admin ko'rib chiqadi va 24 soat ichida javob beradi.",
        reply_markup=back_kb()
    )

    # Notify admin
    try:
        name = message.from_user.full_name or message.from_user.username or str(message.from_user.id)
        await bot.send_message(
            ADMIN_ID,
            f"💳 <b>Yangi chiqarish so'rovi #{req_id}</b>\n\n"
            f"👤 {name} (ID: <code>{message.from_user.id}</code>)\n"
            f"💰 {amount:,.0f} so'm\n"
            f"💳 {masked}",
            reply_markup=__import__('bot.keyboards', fromlist=['admin_req_actions_kb']).admin_req_actions_kb(req_id)
        )
    except Exception:
        pass
