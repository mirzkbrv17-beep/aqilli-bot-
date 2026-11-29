import os
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, WebAppInfo
)

MINIAPP_URL = os.getenv("MINIAPP_URL", "https://yourapp.onrender.com")


def main_menu_kb(user_id: int, is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🎰 Mini App ochish", web_app=WebAppInfo(url=f"{MINIAPP_URL}/miniapp?user_id={user_id}"))],
        [
            InlineKeyboardButton(text="💰 Balans", callback_data="balance"),
            InlineKeyboardButton(text="👥 Do'stlar", callback_data="friends"),
        ],
        [
            InlineKeyboardButton(text="📋 Vazifalar", callback_data="tasks_list"),
            InlineKeyboardButton(text="💳 Chiqarish", callback_data="withdraw"),
        ],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton(text="⚙️ Admin panel", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_kb(callback: str = "back_main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data=callback)]
    ])


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin_users"),
            InlineKeyboardButton(text="📋 Vazifalar", callback_data="admin_tasks"),
        ],
        [
            InlineKeyboardButton(text="💳 So'rovlar", callback_data="admin_requests"),
            InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats"),
        ],
        [
            InlineKeyboardButton(text="📢 Autopost", callback_data="admin_autopost"),
            InlineKeyboardButton(text="⚙️ Sozlamalar", callback_data="admin_settings"),
        ],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_main")],
    ])


def admin_tasks_kb(tasks: list) -> InlineKeyboardMarkup:
    rows = []
    for t in tasks:
        status = "✅" if t.is_active else "❌"
        rows.append([InlineKeyboardButton(
            text=f"{status} {t.title} (+{t.spins_reward} spin)",
            callback_data=f"admin_task_{t.id}"
        )])
    rows.append([InlineKeyboardButton(text="➕ Vazifa qo'shish", callback_data="admin_add_task")])
    rows.append([InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_task_actions_kb(task_id: int, is_active: bool) -> InlineKeyboardMarkup:
    toggle_text = "❌ O'chirish" if is_active else "✅ Yoqish"
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=toggle_text, callback_data=f"task_toggle_{task_id}"),
            InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"task_delete_{task_id}"),
        ],
        [InlineKeyboardButton(text="⬅️ Vazifalar", callback_data="admin_tasks")],
    ])


def tasks_list_kb(tasks: list, completed_ids: list) -> InlineKeyboardMarkup:
    rows = []
    for t in tasks:
        done = t.id in completed_ids
        icon = "✅" if done else "🔘"
        rows.append([InlineKeyboardButton(
            text=f"{icon} {t.title} (+{t.spins_reward} spin)",
            callback_data=f"task_do_{t.id}" if not done else f"task_done_{t.id}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def withdrawal_confirm_kb(amount: float, card: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"withdraw_confirm_{amount}_{card}"),
            InlineKeyboardButton(text="❌ Bekor", callback_data="back_main"),
        ]
    ])


def admin_requests_kb(requests: list) -> InlineKeyboardMarkup:
    rows = []
    for r in requests:
        rows.append([InlineKeyboardButton(
            text=f"#{r.id} | {r.amount:,.0f} so'm | {r.status}",
            callback_data=f"admin_req_{r.id}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_req_actions_kb(req_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"req_approve_{req_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"req_reject_{req_id}"),
        ],
        [InlineKeyboardButton(text="⬅️ So'rovlar", callback_data="admin_requests")],
    ])


def autopost_kb(is_enabled: bool) -> InlineKeyboardMarkup:
    toggle = "❌ O'chirish" if is_enabled else "✅ Yoqish"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=toggle, callback_data="autopost_toggle")],
        [
            InlineKeyboardButton(text="🖼 Rasm o'zgartirish", callback_data="autopost_image"),
            InlineKeyboardButton(text="📢 Kanal o'zgartirish", callback_data="autopost_channel"),
        ],
        [
            InlineKeyboardButton(text="⏰ Jadval o'zgartirish", callback_data="autopost_schedule"),
            InlineKeyboardButton(text="📜 Tarix", callback_data="autopost_history"),
        ],
        [InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin_panel")],
    ])
