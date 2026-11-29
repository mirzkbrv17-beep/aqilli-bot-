import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import (
    BigInteger, String, Integer, Float, Boolean, DateTime, Text,
    ForeignKey, func, Enum as SAEnum
)
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("postgres://", "postgresql+asyncpg://", 1)

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), nullable=True)
    full_name: Mapped[str] = mapped_column(String(128), nullable=True)
    balance: Mapped[float] = mapped_column(Float, default=0.0)
    free_spins: Mapped[int] = mapped_column(Integer, default=3)
    total_spins: Mapped[int] = mapped_column(Integer, default=0)
    total_earned: Mapped[float] = mapped_column(Float, default=0.0)
    referral_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=True)
    referred_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    last_active: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    referrals_sent: Mapped[list["User"]] = relationship("User", foreign_keys=[referred_by])
    spin_history: Mapped[list["SpinHistory"]] = relationship("SpinHistory", back_populates="user")
    withdrawals: Mapped[list["WithdrawalRequest"]] = relationship("WithdrawalRequest", back_populates="user")
    task_completions: Mapped[list["TaskCompletion"]] = relationship("TaskCompletion", back_populates="user")


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(128))
    channel_link: Mapped[str] = mapped_column(String(256))
    channel_id: Mapped[str] = mapped_column(String(64), nullable=True)
    spins_reward: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    completions: Mapped[list["TaskCompletion"]] = relationship("TaskCompletion", back_populates="task")


class TaskCompletion(Base):
    __tablename__ = "task_completions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id"))
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="task_completions")
    task: Mapped["Task"] = relationship("Task", back_populates="completions")


class SpinHistory(Base):
    __tablename__ = "spin_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    result: Mapped[float] = mapped_column(Float)
    spin_type: Mapped[str] = mapped_column(String(16), default="free")  # free / paid
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="spin_history")


class WithdrawalRequest(Base):
    __tablename__ = "withdrawal_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    amount: Mapped[float] = mapped_column(Float)
    card_number: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending/approved/rejected
    admin_note: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="withdrawals")


class AutopostConfig(Base):
    __tablename__ = "autopost_config"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[str] = mapped_column(String(64), nullable=True)
    channel_username: Mapped[str] = mapped_column(String(64), nullable=True)
    image_path: Mapped[str] = mapped_column(String(256), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    schedule_slots: Mapped[str] = mapped_column(String(256), default="08:00,10:00,12:00,15:00,18:00,21:00")
    posts_per_slot: Mapped[int] = mapped_column(Integer, default=20)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())


class AutopostHistory(Base):
    __tablename__ = "autopost_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[str] = mapped_column(String(64))
    slot_time: Mapped[str] = mapped_column(String(8))
    posts_sent: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())


class BotSettings(Base):
    __tablename__ = "bot_settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Seed default settings
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(select(BotSettings).where(BotSettings.key == "min_withdrawal"))
        if not result.scalar_one_or_none():
            settings = [
                BotSettings(key="min_withdrawal", value="10000"),
                BotSettings(key="referral_required", value="10"),
                BotSettings(key="spin_cost", value="0"),
                BotSettings(key="welcome_spins", value="3"),
            ]
            session.add_all(settings)
            await session.commit()
        # Seed autopost config if not exists
        result2 = await session.execute(select(AutopostConfig))
        if not result2.scalar_one_or_none():
            session.add(AutopostConfig())
            await session.commit()


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
