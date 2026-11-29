import os
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command

from bot.utils import get_or_create_user, count_valid_referrals, get_setting
from bot.keyboards import main_menu_kb
from bot.database import AsyncSessionLocal, User, SpinHistory, WithdrawalRequest
from sqlalchemy import select, func

router = Router()

MINIAPP_URL = os.getenv("MINIAPP_URL", "https://yourapp.onrender.com")


@router.message(CommandStart())
async def cmd_start(message: Message):
    args = message.text.split(maxsplit=1)
    ref_code = args[1] if len(args) > 1 else None

    user = await get_or_create_user(
        user_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        ref_code=ref_code
    )

    welcome = (
        f"🌟 <b>Xush kelibsiz, {message.from_user.first_name}!</b>\n\n"
        f"🎰 <b>OmadliKun</b> — Telegramdagi eng omadli o'yin platformasi!\n\n"
        f"💎 Sizda: <b>{user.free_spins} ta bepul aylanish</b>\n"
        f"💰 Balans: <b>{user.balance:,.0f} so'm</b>\n\n"
        f"🎁 Vazifalarni bajaring — ko'proq spin oling!\n"
        f"👥 Do'stlarni taklif qiling — mukofot qozonining!\n\n"
        f"👇 Quyidagi menyu orqali boshlang:"
    )

    await message.answer(welcome, reply_markup=main_menu_kb(message.from_user.id, user.is_admin))


@router.callback_query(F.data == "back_main")
async def back_main(cb: CallbackQuery):
    async with AsyncSessionLocal() as session:
        user = await session.get(User, cb.from_user.id)

    if not user:
        await cb.answer("Avval /start yuboring")
        return

    text = (
        f"🏠 <b>Bosh menyu</b>\n\n"
        f"💰 Balans: <b>{user.balance:,.0f} so'm</b>\n"
        f"🎰 Bepul spinlar: <b>{user.free_spins} ta</b>\n"
        f"📊 Jami yutgan: <b>{user.total_earned:,.0f} so'm</b>"
    )
    await cb.message.edit_text(text, reply_markup=main_menu_kb(cb.from_user.id, user.is_admin))
    await cb.answer()


@router.callback_query(F.data == "balance")
async def show_balance(cb: CallbackQuery):
    async with AsyncSessionLocal() as session:
        user = await session.get(User, cb.from_user.id)
        spin_count = await session.execute(
            select(func.count()).where(SpinHistory.user_id == cb.from_user.id)
        )
        total_spins = spin_count.scalar() or 0

        ref_count = await session.execute(
            select(func.count()).where(User.referred_by == cb.from_user.id)
        )
        refs = ref_count.scalar() or 0

    from bot.keyboards import back_kb
    text = (
        f"💰 <b>Mening hisobim</b>\n\n"
        f"👤 Ism: <b>{user.full_name or 'Nomaʼlum'}</b>\n"
        f"🆔 ID: <code>{user.id}</code>\n\n"
        f"💵 Balans: <b>{user.balance:,.0f} so'm</b>\n"
        f"🎰 Bepul spinlar: <b>{user.free_spins} ta</b>\n"
        f"📈 Jami yutgan: <b>{user.total_earned:,.0f} so'm</b>\n"
        f"🎡 Jami aylanishlar: <b>{total_spins} ta</b>\n"
        f"👥 Taklif qilganlar: <b>{refs} ta</b>\n\n"
        f"🔑 Referal kod: <code>{user.referral_code}</code>"
    )
    await cb.message.edit_text(text, reply_markup=back_kb())
    await cb.answer()


@router.callback_query(F.data == "friends")
async def show_friends(cb: CallbackQuery):
    async with AsyncSessionLocal() as session:
        user = await session.get(User, cb.from_user.id)
        ref_result = await session.execute(
            select(User).where(User.referred_by == cb.from_user.id).order_by(User.created_at.desc()).limit(10)
        )
        friends = ref_result.scalars().all()

    ref_required = int(await get_setting("referral_required", "10"))
    ref_count = len(friends)

    bot_username = os.getenv("BOT_USERNAME", "OmadliKunBot")
    ref_link = f"https://t.me/{bot_username}?start={user.referral_code}"

    friends_text = ""
    for i, f in enumerate(friends, 1):
        name = f.full_name or f.username or f"ID:{f.id}"
        friends_text += f"  {i}. {name}\n"

    can_withdraw = "✅ Chiqarish mumkin" if ref_count >= ref_required else f"❌ Kerak: {ref_required} ta (siz: {ref_count} ta)"

    from bot.keyboards import back_kb
    text = (
        f"👥 <b>Do'stlarim</b>\n\n"
        f"🔗 Referal havola:\n<code>{ref_link}</code>\n\n"
        f"📊 Taklif qilganlar: <b>{ref_count} ta</b>\n"
        f"🎁 Chiqarish holati: {can_withdraw}\n\n"
        + (f"<b>So'nggi do'stlar:</b>\n{friends_text}" if friends_text else "Hali hech kim taklif qilinmagan")
    )
    await cb.message.edit_text(text, reply_markup=back_kb())
    await cb.answer()
