# 🎰 OmadliKun Bot

Premium Telegram bot + Mini App: Roulette, Tasks, Referrals, Withdrawals, Autopost.

## Stack
- **Bot:** Python + aiogram 3
- **DB:** PostgreSQL + SQLAlchemy async
- **Web:** FastAPI + HTML/CSS/JS Mini App
- **Deploy:** Render (Docker)

---

## 🚀 Render-ga Deploy qilish

### 1. GitHub-ga yuklash
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/username/omadlikkun-bot
git push -u origin main
```

### 2. Render.com-da yangi Web Service yaratish
- **New** → **Web Service**
- GitHub repo'ni ulang
- **Environment:** Docker
- **Region:** Frankfurt

### 3. Environment Variables qo'shish
```
BOT_TOKEN        = BotFather'dan olgan token
ADMIN_ID         = Sizning Telegram ID'ingiz
BOT_USERNAME     = OmadliKunBot  (@ siz)
WEBHOOK_URL      = https://your-app.onrender.com
MINIAPP_URL      = https://your-app.onrender.com
PORT             = 8000
```

### 4. PostgreSQL ulash
- **New** → **PostgreSQL** → "omadlikkun-db" nomi
- Web service'da: **Environment** → `DATABASE_URL` → "From Database" → connectionString

### 5. BotFather sozlamalari
```
/setdomain → your-app.onrender.com    (Mini App uchun)
/setmenubutton → Web App URL
```

### 6. Admin sozlamalari
Bot ishga tushgach, admindan `/start` bosing.
Admin panel avtomatik ko'rinadi (ADMIN_ID mos kelsa).

---

## 📱 Mini App sozlash
BotFather'da:
1. `/newapp` → bot tanlang
2. URL: `https://your-app.onrender.com/miniapp`
3. Yoki Menu Button sifatida qo'shing

---

## ⚙️ Bot buyruqlari (admin)
- Autopost: Admin panel → Autopost
- Vazifalar: Admin panel → Vazifalar → Qo'shish
- So'rovlar: Admin panel → So'rovlar

---

## 📁 Fayl tuzilishi
```
omadlikkun/
├── bot/
│   ├── main.py          # Entry point
│   ├── database.py      # Models
│   ├── utils.py         # Helpers
│   ├── keyboards.py     # Inline keyboards
│   ├── scheduler.py     # APScheduler (autopost)
│   ├── webhook.py       # FastAPI + Mini App API
│   └── handlers/
│       ├── start.py
│       ├── admin.py
│       ├── tasks.py
│       ├── referrals.py
│       └── withdrawal.py
├── miniapp/
│   └── index.html       # Full Mini App SPA
├── migrations/          # Alembic
├── Dockerfile
├── render.yaml
├── requirements.txt
└── .env.example
```

---

## ⚠️ Demo Post Ogohlantirish
Autopost funksiyasi **demo ma'lumotlar** bilan ishlaydi.
Barcha post oxirida "⚠️ Bu demo namoyish. Haqiqiy to'lov emas." yoziladi.
Bu foydalanuvchilarni aldamaslik uchun majburiy.
