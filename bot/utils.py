import random
import string
import os
from aiogram import Bot
from sqlalchemy import select, func
from bot.database import AsyncSessionLocal, User, BotSettings

ROULETTE_PRIZES = [
    {"amount": 500,   "prob": 0.30, "label": "500 so'm"},
    {"amount": 1000,  "prob": 0.25, "label": "1 000 so'm"},
    {"amount": 2000,  "prob": 0.18, "label": "2 000 so'm"},
    {"amount": 5000,  "prob": 0.12, "label": "5 000 so'm"},
    {"amount": 10000, "prob": 0.08, "label": "10 000 so'm"},
    {"amount": 25000, "prob": 0.04, "label": "25 000 so'm"},
    {"amount": 50000, "prob": 0.02, "label": "50 000 so'm"},
    {"amount": 0,     "prob": 0.01, "label": "Yutqazdingiz 😢"},
]


def spin_roulette() -> dict:
    r = random.random()
    cumulative = 0.0
    for prize in ROULETTE_PRIZES:
        cumulative += prize["prob"]
        if r < cumulative:
            return prize
    return ROULETTE_PRIZES[-1]


def generate_ref_code(length=8) -> str:
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))


async def get_or_create_user(user_id: int, username: str = None, full_name: str = None, ref_code: str = None) -> User:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            # Determine referred_by
            referred_by = None
            if ref_code:
                ref_result = await session.execute(select(User).where(User.referral_code == ref_code))
                referrer = ref_result.scalar_one_or_none()
                if referrer and referrer.id != user_id:
                    referred_by = referrer.id

            # Get welcome spins setting
            ws_result = await session.execute(select(BotSettings).where(BotSettings.key == "welcome_spins"))
            ws = ws_result.scalar_one_or_none()
            welcome_spins = int(ws.value) if ws else 3

            user = User(
                id=user_id,
                username=username,
                full_name=full_name,
                referral_code=generate_ref_code(),
                referred_by=referred_by,
                free_spins=welcome_spins,
                is_admin=(str(user_id) == os.getenv("ADMIN_ID", "0"))
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
        else:
            # Update name
            if username:
                user.username = username
            if full_name:
                user.full_name = full_name
            await session.commit()
        return user


async def get_setting(key: str, default: str = "") -> str:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(BotSettings).where(BotSettings.key == key))
        s = result.scalar_one_or_none()
        return s.value if s else default


async def set_setting(key: str, value: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(BotSettings).where(BotSettings.key == key))
        s = result.scalar_one_or_none()
        if s:
            s.value = value
        else:
            session.add(BotSettings(key=key, value=value))
        await session.commit()


async def count_valid_referrals(user_id: int) -> int:
    """Count users referred by this user"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(func.count()).where(User.referred_by == user_id)
        )
        return result.scalar() or 0


async def check_channel_subscription(bot: Bot, user_id: int, channel_id: str) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=channel_id, user_id=user_id)
        return member.status not in ("left", "kicked", "banned")
    except Exception:
        return False


DEMO_NAMES = [
    "Jasur T.", "Malika S.", "Bobur A.", "Zulfiya K.", "Sherzod R.",
    "Nilufar M.", "Doniyor X.", "Feruza B.", "Ulugbek N.", "Sarvinoz Y.",
    "Nodir H.", "Mohira G.", "Eldor P.", "Dilnoza C.", "Kamol J.",
    "Barno U.", "Mansur L.", "Gavhar Q.", "Timur V.", "Nozima F.",
]

DEMO_AMOUNTS = [5000, 10000, 15000, 25000, 50000, 2000, 7500, 12000, 30000, 100000]


def generate_demo_post(index: int) -> str:
    name = DEMO_NAMES[index % len(DEMO_NAMES)]
    amount = random.choice(DEMO_AMOUNTS)
    days_ago = random.randint(0, 7)
    hour = random.randint(9, 22)
    minute = random.choice([0, 15, 30, 45])

    lines = [
        "🎰 <b>OmadliKun Bot</b> — Demo natija",
        "",
        f"👤 <b>Foydalanuvchi:</b> {name}",
        f"💰 <b>Yutug'i:</b> {amount:,} so'm".replace(",", " "),
        f"🕐 <b>Vaqt:</b> bugun -{days_ago} kun, {hour:02d}:{minute:02d}",
        "",
        "⚠️ <i>Bu demo namoyish. Haqiqiy to'lov emas.</i>",
        "",
        "👉 @OmadliKunBot — O'zing sinab ko'r!",
    ]
    return "\n".join(lines)
