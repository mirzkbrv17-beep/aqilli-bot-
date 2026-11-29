import os
import json
import logging
from pathlib import Path
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from aiogram import Bot, Dispatcher
from aiogram.types import Update
from sqlalchemy import select, func

logger = logging.getLogger(__name__)


def create_app(bot: Bot, dp: Dispatcher) -> FastAPI:
    app = FastAPI(title="OmadliKun Bot")

    # Mount miniapp static files
    miniapp_path = Path(__file__).parent.parent / "miniapp"
    if miniapp_path.exists():
        app.mount("/static", StaticFiles(directory=str(miniapp_path)), name="static")

    @app.post("/webhook")
    async def webhook(request: Request):
        body = await request.body()
        update = Update.model_validate_json(body)
        await dp.feed_update(bot, update)
        return Response(status_code=200)

    @app.get("/miniapp")
    async def miniapp(user_id: int = 0):
        index = miniapp_path / "index.html"
        if index.exists():
            html = index.read_text()
            return HTMLResponse(html)
        return HTMLResponse("<h1>Mini App not found</h1>", status_code=404)

    # API endpoints for Mini App
    @app.get("/api/user/{user_id}")
    async def get_user(user_id: int):
        from bot.database import AsyncSessionLocal, User, SpinHistory
        async with AsyncSessionLocal() as session:
            user = await session.get(User, user_id)
            if not user:
                return JSONResponse({"error": "not found"}, status_code=404)

            spin_count = (await session.execute(
                select(func.count()).where(SpinHistory.user_id == user_id)
            )).scalar()

            ref_count = (await session.execute(
                select(func.count()).where(User.referred_by == user_id)
            )).scalar()

        return {
            "id": user.id,
            "name": user.full_name or user.username or f"User {user.id}",
            "username": user.username,
            "balance": user.balance,
            "free_spins": user.free_spins,
            "total_earned": user.total_earned,
            "total_spins": user.total_spins,
            "referral_code": user.referral_code,
            "referrals": ref_count,
            "spin_count": spin_count,
        }

    @app.post("/api/spin/{user_id}")
    async def do_spin(user_id: int):
        from bot.database import AsyncSessionLocal, User, SpinHistory
        from bot.utils import spin_roulette
        async with AsyncSessionLocal() as session:
            user = await session.get(User, user_id)
            if not user:
                return JSONResponse({"error": "not found"}, status_code=404)
            if user.free_spins <= 0:
                return JSONResponse({"error": "no_spins", "message": "Bepul spinlar tugadi!"}, status_code=400)

            prize = spin_roulette()
            user.free_spins -= 1
            user.balance += prize["amount"]
            user.total_earned += prize["amount"]
            user.total_spins += 1

            session.add(SpinHistory(
                user_id=user_id,
                result=prize["amount"],
                spin_type="free"
            ))
            await session.commit()

        return {
            "amount": prize["amount"],
            "label": prize["label"],
            "new_balance": user.balance,
            "free_spins": user.free_spins,
        }

    @app.get("/api/tasks/{user_id}")
    async def get_tasks(user_id: int):
        from bot.database import AsyncSessionLocal, Task, TaskCompletion
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Task).where(Task.is_active == True))
            tasks = result.scalars().all()
            done_result = await session.execute(
                select(TaskCompletion.task_id).where(TaskCompletion.user_id == user_id)
            )
            completed_ids = [r[0] for r in done_result.all()]

        return [
            {
                "id": t.id,
                "title": t.title,
                "channel_link": t.channel_link,
                "spins_reward": t.spins_reward,
                "completed": t.id in completed_ids,
            }
            for t in tasks
        ]

    @app.get("/api/history/{user_id}")
    async def get_history(user_id: int):
        from bot.database import AsyncSessionLocal, SpinHistory
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(SpinHistory).where(SpinHistory.user_id == user_id)
                .order_by(SpinHistory.created_at.desc()).limit(20)
            )
            history = result.scalars().all()

        return [
            {
                "id": h.id,
                "amount": h.result,
                "type": h.spin_type,
                "date": h.created_at.isoformat(),
            }
            for h in history
        ]

    @app.get("/api/referrals/{user_id}")
    async def get_referrals(user_id: int):
        from bot.database import AsyncSessionLocal, User
        from bot.utils import get_setting
        async with AsyncSessionLocal() as session:
            user = await session.get(User, user_id)
            result = await session.execute(
                select(User).where(User.referred_by == user_id)
                .order_by(User.created_at.desc())
            )
            friends = result.scalars().all()

        ref_required = int(await get_setting("referral_required", "10"))
        bot_username = os.getenv("BOT_USERNAME", "OmadliKunBot")

        return {
            "referral_link": f"https://t.me/{bot_username}?start={user.referral_code}",
            "referral_code": user.referral_code,
            "count": len(friends),
            "required": ref_required,
            "can_withdraw": len(friends) >= ref_required,
            "friends": [
                {
                    "name": f.full_name or f.username or f"User {f.id}",
                    "date": f.created_at.strftime("%d.%m.%Y"),
                }
                for f in friends
            ]
        }

    @app.post("/api/withdraw/{user_id}")
    async def request_withdrawal(user_id: int, request: Request):
        from bot.database import AsyncSessionLocal, User, WithdrawalRequest
        from bot.utils import get_setting, count_valid_referrals
        body = await request.json()
        amount = float(body.get("amount", 0))
        card = str(body.get("card", "")).replace(" ", "")

        if not card.isdigit() or len(card) < 16:
            return JSONResponse({"error": "Noto'g'ri karta raqami!"}, status_code=400)

        min_wd = int(await get_setting("min_withdrawal", "10000"))
        ref_required = int(await get_setting("referral_required", "10"))
        ref_count = await count_valid_referrals(user_id)

        if ref_count < ref_required:
            return JSONResponse({"error": f"Kamida {ref_required} ta referal kerak!"}, status_code=400)

        async with AsyncSessionLocal() as session:
            user = await session.get(User, user_id)
            if not user:
                return JSONResponse({"error": "Foydalanuvchi topilmadi!"}, status_code=404)
            if user.balance < min_wd:
                return JSONResponse({"error": f"Minimal chiqarish {min_wd:,} so'm!"}, status_code=400)
            if amount > user.balance:
                return JSONResponse({"error": "Balans yetarli emas!"}, status_code=400)

            masked = f"{card[:4]} **** **** {card[-4:]}"
            user.balance -= amount
            req = WithdrawalRequest(user_id=user_id, amount=amount, card_number=masked)
            session.add(req)
            await session.commit()

        # Notify admin
        try:
            user_obj = await _get_user_name(user_id)
            await bot.send_message(
                os.getenv("ADMIN_ID", "0"),
                f"💳 <b>Yangi so'rov (Mini App)</b>\n\n"
                f"👤 {user_obj}\n💰 {amount:,.0f} so'm\n💳 {masked}",
            )
        except Exception:
            pass

        return {"success": True, "message": "So'rov yuborildi!"}

    async def _get_user_name(user_id: int) -> str:
        from bot.database import AsyncSessionLocal, User
        async with AsyncSessionLocal() as session:
            user = await session.get(User, user_id)
            return user.full_name or user.username or str(user_id) if user else str(user_id)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app
