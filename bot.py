import asyncio
import json
import os
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    PreCheckoutQuery,
    WebAppInfo,
    ReplyKeyboardMarkup,
    KeyboardButton,
)

BOT_TOKEN = "9222571973:AAGgzgi0p8RDRG8LKh71Z9JRAmEsGRC0Gdc"
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://sizning-saytingiz.uz/index.html")
DB_PATH = os.getenv("DB_PATH", "bc_kristall.db")

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cur = conn.cursor()

cur.executescript("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    bc_balance INTEGER DEFAULT 200,
    stars_balance INTEGER DEFAULT 0,
    public_cards INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS user_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    code TEXT,
    status TEXT,
    title TEXT,
    serial TEXT
);

CREATE TABLE IF NOT EXISTS market_cards (
    code TEXT PRIMARY KEY,
    status TEXT,
    title TEXT,
    drop_rate TEXT,
    stock INTEGER,
    sold INTEGER,
    stars_price INTEGER,
    bc_price INTEGER
);
""")
conn.commit()
def seed_market():
    cur.execute("SELECT COUNT(*) FROM market_cards")
    if cur.fetchone()[0] > 0:
        return

    base_cards = [
        ("c01", "Common", "Zaxar tomchisi", "60%", 50, 1, 5, 40),
        ("c02", "Common", "Temir qalqon", "60%", 50, 1, 5, 40),
        ("c03", "Common", "Oʻrmon xanjar", "60%", 50, 1, 5, 45),
        ("c04", "Common", "Tosh bolta", "58%", 50, 1, 5, 45),
    ]

    extra = {
        "Common": ["Kichik shifo","Qum soati","Yogʻoch kamon","Tuman qalpoq","Mis tanga","Choʻgʻ uchquni","Qoya parcha","Qishloq qoʻriqchi","Yashil ildiz","Oddiy nayza","Qora qaldirgʻoch","Sovuq shamol","Tuproq devor","Sariq chiroq","Tezkor qadam","Kuzgi barg"],
        "Rare": ["Kristall qalqon","Kumush qilich","Muz kamoni","Chaqmoq toshi","Dengiz marvaridi","Boʻron qanoti","Zaharli xanjar","Oy nuri","Poʻlat zirh","Soya boʻrisi","Sehrli eliksir","Qizil yoqut","Koʻk safir","Yashil zumrad","Qadimiy kalit"],
        "Epic": ["Soya Xanjar","Alanga qilichi","Muzli boʻron","Qorongʻu ritsar","Yulduzli toj","Oltin grifon","Ruhlar bolta","Samoviy qalqon","Vaqtni toʻxtatuvchi","Qonli oy"],
        "Legendary": ["Olovli Ajdar","Abadiy Feniks","Koinot hukmdori","Taqdir qilichi","Afsungar imperator"],
    }

    cfg = {
        "Common": ("55%", 90, 6, 55),
        "Rare": ("22%", 45, 18, 150),
        "Epic": ("9%", 16, 35, 300),
        "Legendary": ("3%", 6, 75, 700),
    }

    rows = list(base_cards)
    for status, titles in extra.items():
        drop_r, stock, st_p, bc_p = cfg[status]
        for i, title in enumerate(titles):
            code = f"{status[0].lower()}{i + 5}"
            rows.append((code, status, title, drop_r, stock, 0, st_p, bc_p))

    cur.executemany(
        "INSERT OR IGNORE INTO market_cards VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()


def ensure_user(message: Message):
    uid = message.from_user.id
    uname = f"@{message.from_user.username}" if message.from_user.username else f"id_{uid}"
    fname = message.from_user.full_name or "Foydalanuvchi"

    cur.execute(
        "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
        (uid, uname, fname),
    )
    cur.execute(
        "UPDATE users SET username = ?, full_name = ? WHERE user_id = ?",
        (uname, fname, uid),
    )

    cur.execute("SELECT COUNT(*) FROM user_cards WHERE user_id = ?", (uid,))
    if cur.fetchone()[0] == 0:
        starter = [
            (uid, "c01", "Common", "Zaxar tomchisi", "#1"),
            (uid, "c02", "Common", "Temir qalqon", "#1"),
            (uid, "c03", "Common", "Oʻrmon xanjar", "#1"),
            (uid, "c04", "Common", "Tosh bolta", "#1"),
        ]
        cur.executemany(
            "INSERT INTO user_cards (user_id, code, status, title, serial) VALUES (?, ?, ?, ?, ?)",
            starter,
        )
    conn.commit()


def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💎 BC Kristall Market", web_app=WebAppInfo(url=WEBAPP_URL))],
            [KeyboardButton(text="💰 Balans va kartalar")],
        ],
        resize_keyboard=True,
    )


dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message):
    ensure_user(message)
    await message.answer(
        "💎 <b>BC Kristall 3D NFT Market</b>ga xush kelibsiz!\n\n"
        "Pastdagi tugma orqali Mini App’ni oching yoki balansingizni tekshiring.",
        reply_markup=main_keyboard(),
        parse_mode="HTML",
    )


@dp.message(F.text == "💰 Balans va kartalar")
async def show_stats(message: Message):
    ensure_user(message)
    uid = message.from_user.id
    cur.execute("SELECT bc_balance, stars_balance FROM users WHERE user_id = ?", (uid,))
    bc, st = cur.fetchone()
    cur.execute("SELECT title, status, serial FROM user_cards WHERE user_id = ?", (uid,))
    cards = cur.fetchall()
    cards_text = "\n".join([f"• {t} ({s}, {ser})" for t, s, ser in cards]) or "Hozircha karta yoʻq"
    await message.answer(
        f"👤 ID: <code>{uid}</code>\n"
        f"💎 BC: <b>{bc}</b> | ⭐ Stars: <b>{st}</b>\n\n"
        f"🃏 <b>Kartalaringiz ({len(cards)}):</b>\n{cards_text}",
        parse_mode="HTML",
    )


@dp.message(F.web_app_data)
async def handle_webapp_data(message: Message, bot: Bot):
    ensure_user(message)
    uid = message.from_user.id
    try:
        payload = json.loads(message.web_app_data.data)
    except Exception:
        return

    if payload.get("action") == "buy_stars":
        code = payload.get("code")
        cur.execute(
            "SELECT title, status, stars_price, stock FROM market_cards WHERE code = ?",
            (code,),
        )
        row = cur.fetchone()
        if not row or row[3] <= 0:
            await message.answer("❌ Bu karta hozir sotuvda tugagan.")
            return

        title, status, stars_price, _ = row
        await bot.send_invoice(
            chat_id=uid,
            title=f"3D NFT: {title}",
            description=f"Daraja: {status} | Kod: {code}",
            payload=f"card:{code}:{uid}",
            currency="XTR",
            prices=[{"label": title, "amount": int(stars_price)}],
        )


@dp.pre_checkout_query()
async def pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@dp.message(F.successful_payment)
async def successful_payment(message: Message):
    ensure_user(message)
    uid = message.from_user.id
    payload = message.successful_payment.invoice_payload
    parts = payload.split(":")
    if len(parts) < 3 or parts[0] != "card":
        return

    code = parts[1]
    cur.execute("SELECT title, status, stock, sold FROM market_cards WHERE code = ?", (code,))
    row = cur.fetchone()
    if not row:
        return

    title, status, stock, sold = row
    new_sold = sold + 1
    new_stock = max(0, stock - 1)
    serial = f"#{new_sold}"

    cur.execute(
        "UPDATE market_cards SET stock = ?, sold = ? WHERE code = ?",
        (new_stock, new_sold, code),
    )
    cur.execute(
        "INSERT INTO user_cards (user_id, code, status, title, serial) VALUES (?, ?, ?, ?, ?)",
        (uid, code, status, title, serial),
    )
    cur.execute(
        "UPDATE users SET stars_balance = stars_balance + ? WHERE user_id = ?",
        (message.successful_payment.total_amount, uid),
    )
    conn.commit()

    await message.answer(
        f"✅ Toʻlov muvaffaqiyatli oʻtdi!\n"
        f"Sizga <b>{title}</b> (<code>{status}</code>, {serial}) kartasi qoʻshildi.",
        parse_mode="HTML",
    )


async def main():
    seed_market()
    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
