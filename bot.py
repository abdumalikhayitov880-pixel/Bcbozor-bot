import asyncio
import json
import logging
import os
import sqlite3
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    MenuButtonWebApp,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9222571973:AAGgzgi0p8RDRG8LKh71Z9JRAmEsGRC0Gdc")
WEBAPP_URL = "https://abdumalikhayitov880-pixel.github.io/Bcbozor-bot/"
DB_PATH = os.getenv("DB_PATH", "bc_kristall.db")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisi (environment variable) ko'rsatilmagan!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            bc_balance INTEGER NOT NULL DEFAULT 100,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            tx_type TEXT NOT NULL,
            amount INTEGER NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            nft_name TEXT NOT NULL,
            price_bc INTEGER NOT NULL,
            acquired_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def ensure_user(user_id: int, username: str | None, full_name: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        now = datetime.utcnow().isoformat()
        cur.execute(
            "INSERT INTO users (user_id, username, full_name, bc_balance, created_at) VALUES (?, ?, ?, 100, ?)",
            (user_id, username or "", full_name or "", now),
        )
        cur.execute(
            "INSERT INTO transactions (user_id, tx_type, amount, details, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, "bonus", 100, "Start bonus", now),
        )
    conn.commit()
    conn.close()


def get_user_info(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT bc_balance FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    balance = row[0] if row else 0

    cur.execute("SELECT COUNT(*) FROM inventory WHERE user_id = ?", (user_id,))
    nft_count = cur.fetchone()[0]

    cur.execute(
        "SELECT tx_type, amount, details, created_at FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT 5",
        (user_id,),
    )
    txs = cur.fetchall()
    conn.close()
    return balance, nft_count, txs


def add_bc_and_log(user_id: int, amount: int, tx_type: str, details: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE users SET bc_balance = bc_balance + ? WHERE user_id = ?", (amount, user_id))
    cur.execute(
        "INSERT INTO transactions (user_id, tx_type, amount, details, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, tx_type, amount, details, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()


def buy_nft_in_db(user_id: int, nft_name: str, price_bc: int) -> tuple[bool, str]:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT bc_balance FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return False, "Foydalanuvchi topilmadi."
    balance = row[0]
    if balance < price_bc:
        conn.close()
        return False, f"Balans yetarli emas. Sizda {balance} BC bor, {price_bc} BC kerak."

    now = datetime.utcnow().isoformat()
    cur.execute("UPDATE users SET bc_balance = bc_balance - ? WHERE user_id = ?", (price_bc, user_id))
    cur.execute(
        "INSERT INTO inventory (user_id, nft_name, price_bc, acquired_at) VALUES (?, ?, ?, ?)",
        (user_id, nft_name, price_bc, now),
    )
    cur.execute(
        "INSERT INTO transactions (user_id, tx_type, amount, details, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, "buy_nft", -price_bc, f"Xarid: {nft_name}", now),
    )
    conn.commit()
    conn.close()
    return True, f"Tabriklaymiz! '{nft_name}' ({price_bc} BC) xaridi muvaffaqiyatli yakunlandi."


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="BC Kristall (3D Mini App)", web_app=WebAppInfo(url=WEBAPP_URL))],
            [
                InlineKeyboardButton(text="Balans", callback_data="balance"),
                InlineKeyboardButton(text="Stars (XTR) bilan BC olish", callback_data="topup_menu"),
            ],
        ]
    )


def topup_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="100 BC — 10 ⭐", callback_data="buy_stars_10_100")],
            [InlineKeyboardButton(text="300 BC — 25 ⭐", callback_data="buy_stars_25_300")],
            [InlineKeyboardButton(text="1000 BC — 75 ⭐", callback_data="buy_stars_75_1000")],
        ]
    )


@dp.message(CommandStart())
async def cmd_start(message: Message):
    user = message.from_user
    ensure_user(user.id, user.username, user.full_name)
    await bot.set_chat_menu_button(
        chat_id=message.chat.id,
        menu_button=MenuButtonWebApp(text="BC Kristall", web_app=WebAppInfo(url=WEBAPP_URL)),
    )
    balance, nft_count, _ = get_user_info(user.id)
    await message.answer(
        f"Assalomu alaykum, {user.full_name}!\n\n"
        f"3D NFT bozor — **BC Kristall** botiga xush kelibsiz.\n"
        f"Balansingiz: **{balance} BC**\n"
        f"NFTlaringiz soni: **{nft_count} ta**",
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


@dp.callback_query(F.data == "balance")
async def cb_balance(callback: CallbackQuery):
    ensure_user(callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
    balance, nft_count, txs = get_user_info(callback.from_user.id)
    lines = [f"Balans: **{balance} BC**", f"NFTlar soni: **{nft_count} ta**", "", "Oxirgi amallar:"]
    if not txs:
        lines.append("— Hali tranzaksiyalar yo'q")
    else:
        for tx_type, amount, details, _ in txs:
            sign = "+" if amount > 0 else ""
            lines.append(f"— {sign}{amount} BC ({details or tx_type})")

    await callback.message.answer("\n".join(lines), parse_mode="Markdown", reply_markup=main_keyboard())
    await callback.answer()


@dp.callback_query(F.data == "topup_menu")
async def cb_topup_menu(callback: CallbackQuery):
    await callback.message.answer(
        "Qancha BC olmoqchisiz? To'lov **Telegram Stars (XTR)** orqali amalga oshiriladi:",
        parse_mode="Markdown",
        reply_markup=topup_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("buy_stars_"))
async def cb_buy_stars(callback: CallbackQuery):
    _, _, stars_str, bc_str = callback.data.split("_")
    stars_amount = int(stars_str)
    bc_amount = int(bc_str)

    await bot.send_invoice(
        chat_id=callback.message.chat.id,
        title=f"{bc_amount} BC Kristall balansi",
        description=f"Hisobingizga {bc_amount} BC qo'shiladi",
        payload=f"bc:{bc_amount}:stars:{stars_amount}",
        currency="XTR",
        prices=[LabeledPrice(label=f"{bc_amount} BC", amount=stars_amount)],
    )
    await callback.answer()


@dp.pre_checkout_query()
async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@dp.message(F.successful_payment)
async def on_successful_payment(message: Message):
    payload = message.successful_payment.invoice_payload
    bc_amount = 0
    if payload.startswith("bc:"):
        parts = payload.split(":")
        if len(parts) >= 2:
            bc_amount = int(parts[1])

    if bc_amount > 0:
        ensure_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
        add_bc_and_log(
            message.from_user.id,
            bc_amount,
            "stars_topup",
            f"Stars ({message.successful_payment.total_amount} XTR) evaziga +{bc_amount} BC",
        )
        balance, _, _ = get_user_info(message.from_user.id)
        await message.answer(
            f"To'lov qabul qilindi! Balansingizga **+{bc_amount} BC** qo'shildi.\n"
            f"Joriy balans: **{balance} BC**",
            parse_mode="Markdown",
            reply_markup=main_keyboard(),
        )


@dp.message(F.web_app_data)
async def on_webapp_data(message: Message):
    ensure_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    raw = message.web_app_data.data
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        await message.answer("Mini App ma'lumotini o'qib bo'lmadi.", reply_markup=main_keyboard())
        return

    action = data.get("action")
    if action == "buy_nft":
        nft_name = str(data.get("nft_name", "Kristall NFT"))
        price_bc = int(data.get("price_bc", 0))
        if price_bc <= 0:
            await message.answer("Noto'g'ri narx yuborildi.", reply_markup=main_keyboard())
            return
        ok, text = buy_nft_in_db(message.from_user.id, nft_name, price_bc)
        balance, _, _ = get_user_info(message.from_user.id)
        await message.answer(f"{text}\nJoriy balans: **{balance} BC**", parse_mode="Markdown", reply_markup=main_keyboard())
    elif action == "get_balance":
        balance, nft_count, _ = get_user_info(message.from_user.id)
        await message.answer(
            f"Balansingiz: **{balance} BC**\nNFTlaringiz: **{nft_count} ta**",
            parse_mode="Markdown",
            reply_markup=main_keyboard(),
        )
    else:
        await message.answer("Noma'lum amal qabul qilindi.", reply_markup=main_keyboard())


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
  
