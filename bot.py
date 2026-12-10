import asyncio
import json
import logging
import os
import sqlite3
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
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

BOT_TOKEN = "9222571973:AAGgzgi0p8RDRG8LKh71Z9JRAmEsGRC0Gdc"
WEBAPP_URL = "https://abdumalikhayitov880-pixel.github.io/Bcbozor-bot/"
DB_PATH = os.getenv("DB_PATH", "bc_kristall.db")

# Kerak bo'lsa o'z Telegram ID raqamingizni kiriting, masalan: ADMIN_IDS = {123456789}
ADMIN_IDS: set[int] = set()

INITIAL_NFTS = [
    ("Kristall #1", 0),
    ("Kristall #2", 0),
    ("Kristall #3", 0),
    ("Kristall #4", 0),
]

NFT_CATALOG = {
    "Kristall #1": 10,
    "Kristall #2": 25,
    "Kristall #3": 50,
    "Kristall #4": 100,
}

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def is_admin(user_id: int | None) -> bool:
    return bool(user_id and user_id in ADMIN_IDS)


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
    now = datetime.utcnow().isoformat()
    if not row:
        cur.execute(
            "INSERT INTO users (user_id, username, full_name, bc_balance, created_at) VALUES (?, ?, ?, 100, ?)",
            (user_id, username or "", full_name or "", now),
        )
        cur.execute(
            "INSERT INTO transactions (user_id, tx_type, amount, details, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, "bonus", 100, "Start bonus", now),
        )
        for nft_name, price_bc in INITIAL_NFTS:
            cur.execute(
                "INSERT INTO inventory (user_id, nft_name, price_bc, acquired_at) VALUES (?, ?, ?, ?)",
                (user_id, nft_name, price_bc, now),
            )
    conn.commit()
    conn.close()


def get_user_info(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT bc_balance FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    balance = row[0] if row else 0

    cur.execute("SELECT nft_name FROM inventory WHERE user_id = ? ORDER BY id ASC", (user_id,))
    nfts = [r[0] for r in cur.fetchall()]
    nft_count = len(nfts)

    cur.execute(
        "SELECT tx_type, amount, details, created_at FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT 5",
        (user_id,),
    )
    txs = cur.fetchall()
    conn.close()
    return balance, nft_count, txs, nfts


def get_stats():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    users_count = cur.fetchone()[0]
    cur.execute("SELECT COALESCE(SUM(bc_balance), 0) FROM users")
    total_bc = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM inventory")
    total_nfts = cur.fetchone()[0]
    conn.close()
    return users_count, total_bc, total_nfts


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


def grant_nft_after_payment(user_id: int, nft_name: str, stars_paid: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        "INSERT INTO inventory (user_id, nft_name, price_bc, acquired_at) VALUES (?, ?, ?, ?)",
        (user_id, nft_name, stars_paid, now),
    )
    cur.execute(
        "INSERT INTO transactions (user_id, tx_type, amount, details, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, "buy_nft_stars", -stars_paid, f"Stars ({stars_paid} XTR) evaziga NFT: {nft_name}", now),
    )
    conn.commit()
    conn.close()


def main_keyboard(user_id: int | None = None) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="BC Kristall (3D Mini App)", web_app=WebAppInfo(url=WEBAPP_URL))],
        [
            InlineKeyboardButton(text="Balans", callback_data="balance"),
            InlineKeyboardButton(text="Stars (XTR) bilan BC olish", callback_data="topup_menu"),
        ],
        [InlineKeyboardButton(text="NFT sotib olish (Stars)", callback_data="nft_shop")],
    ]
    if is_admin(user_id):
        rows.append([InlineKeyboardButton(text="Admin statistika", callback_data="admin_stats")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def topup_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="100 BC — 10 ⭐", callback_data="buy_stars_10_100")],
            [InlineKeyboardButton(text="300 BC — 25 ⭐", callback_data="buy_stars_25_300")],
            [InlineKeyboardButton(text="1000 BC — 75 ⭐", callback_data="buy_stars_75_1000")],
        ]
    )


def nft_shop_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    for idx, (nft_name, stars_price) in enumerate(NFT_CATALOG.items()):
        buttons.append(
            [InlineKeyboardButton(text=f"{nft_name} — {stars_price} ⭐", callback_data=f"buynft_{idx}_{stars_price}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(CommandStart())
async def cmd_start(message: Message):
    user = message.from_user
    ensure_user(user.id, user.username, user.full_name)
    await bot.set_chat_menu_button(
        chat_id=message.chat.id,
        menu_button=MenuButtonWebApp(text="BC Kristall", web_app=WebAppInfo(url=WEBAPP_URL)),
    )
    balance, nft_count, _, _ = get_user_info(user.id)
    role_text = "\nRejim: **Admin**" if is_admin(user.id) else ""
    await message.answer(
        f"Assalomu alaykum, {user.full_name}!\n\n"
        f"3D NFT bozor — **BC Kristall** botiga xush kelibsiz.{role_text}\n"
        f"Balansingiz: **{balance} BC**\n"
        f"NFTlaringiz soni: **{nft_count} ta**",
        parse_mode="Markdown",
        reply_markup=main_keyboard(user.id),
    )


@dp.message(Command("mynfts"))
async def cmd_mynfts(message: Message):
    ensure_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    _, nft_count, _, nfts = get_user_info(message.from_user.id)
    if not nfts:
        await message.answer("Sizda hali NFT yo'q.", reply_markup=main_keyboard(message.from_user.id))
        return
    nft_lines = "\n".join(f"{i + 1}. {name}" for i, name in enumerate(nfts))
    await message.answer(
        f"Sizning NFTlaringiz (**{nft_count} ta**):\n\n{nft_lines}",
        parse_mode="Markdown",
        reply_markup=main_keyboard(message.from_user.id),
    )


@dp.message(Command("myid"))
async def cmd_myid(message: Message):
    await message.answer(f"Sizning Telegram ID raqamingiz: `{message.from_user.id}`", parse_mode="Markdown")


@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Sizda admin huquqi yo'q.")
        return
    users_count, total_bc, total_nfts = get_stats()
    await message.answer(
        f"**Admin panel**\n\n"
        f"Foydalanuvchilar: **{users_count} ta**\n"
        f"Jami BC balans: **{total_bc} BC**\n"
        f"Sotilgan NFTlar: **{total_nfts} ta**\n\n"
        f"Balans qo'shish: `/addbc USER_ID MIQDOR`",
        parse_mode="Markdown",
    )


@dp.message(Command("addbc"))
async def cmd_addbc(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Sizda admin huquqi yo'q.")
        return
    parts = (message.text or "").split()
    if len(parts) != 3:
        await message.answer("Ishlatish: `/addbc USER_ID MIQDOR`", parse_mode="Markdown")
        return
    try:
        target_id = int(parts[1])
        amount = int(parts[2])
    except ValueError:
        await message.answer("USER_ID va MIQDOR raqam bo'lishi kerak.")
        return

    ensure_user(target_id, "", f"User {target_id}")
    add_bc_and_log(target_id, amount, "admin_adjust", f"Admin #{message.from_user.id} tomonidan")
    await message.answer(f"Foydalanuvchi `{target_id}` balansiga `{amount}` BC o'zgartirildi.", parse_mode="Markdown")


@dp.callback_query(F.data == "admin_stats")
async def cb_admin_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Sizda admin huquqi yo'q.", show_alert=True)
        return
    users_count, total_bc, total_nfts = get_stats()
    await callback.message.answer(
        f"**Admin statistika**\n"
        f"Foydalanuvchilar: **{users_count} ta**\n"
        f"Jami BC: **{total_bc} BC**\n"
        f"Jami NFT: **{total_nfts} ta**",
        parse_mode="Markdown",
    )
    await callback.answer()


@dp.callback_query(F.data == "balance")
async def cb_balance(callback: CallbackQuery):
    ensure_user(callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
    balance, nft_count, txs, _ = get_user_info(callback.from_user.id)
    lines = [f"Balans: **{balance} BC**", f"NFTlar soni: **{nft_count} ta**", "", "Oxirgi amallar:"]
    if not txs:
        lines.append("— Hali tranzaksiyalar yo'q")
    else:
        for tx_type, amount, details, _ in txs:
            sign = "+" if amount > 0 else ""
            lines.append(f"— {sign}{amount} BC ({details or tx_type})")

    await callback.message.answer("\n".join(lines), parse_mode="Markdown", reply_markup=main_keyboard(callback.from_user.id))
    await callback.answer()


@dp.callback_query(F.data == "topup_menu")
async def cb_topup_menu(callback: CallbackQuery):
    await callback.message.answer(
        "Qancha BC olmoqchisiz? To'lov **Telegram Stars (XTR)** orqali amalga oshiriladi:",
        parse_mode="Markdown",
        reply_markup=topup_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data == "nft_shop")
async def cb_nft_shop(callback: CallbackQuery):
    await callback.message.answer(
        "Sotib olmoqchi bo'lgan NFT ni tanlang (to'lov **Telegram Stars / XTR** orqali):",
        parse_mode="Markdown",
        reply_markup=nft_shop_keyboard(),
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


@dp.callback_query(F.data.startswith("buynft_"))
async def cb_buy_nft_invoice(callback: CallbackQuery):
    _, idx_str, stars_str = callback.data.split("_")
    idx = int(idx_str)
    stars_amount = int(stars_str)
    nft_names = list(NFT_CATALOG.keys())
    if idx < 0 or idx >= len(nft_names):
        await callback.answer("NFT topilmadi.", show_alert=True)
        return

    nft_name = nft_names[idx]
    expected_stars = NFT_CATALOG[nft_name]

    await bot.send_invoice(
        chat_id=callback.message.chat.id,
        title=nft_name,
        description=f"{nft_name} NFT sotib olish ({expected_stars} Stars)",
        payload=f"nft:{idx}:stars:{expected_stars}",
        currency="XTR",
        prices=[LabeledPrice(label=nft_name, amount=expected_stars)],
    )
    await callback.answer()


@dp.pre_checkout_query()
async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@dp.message(F.successful_payment)
async def on_successful_payment(message: Message):
    payment = message.successful_payment
    payload = payment.invoice_payload
    stars_paid = int(payment.total_amount)
    ensure_user(message.from_user.id, message.from_user.username, message.from_user.full_name)

    if payload.startswith("bc:"):
        parts = payload.split(":")
        bc_amount = int(parts[1]) if len(parts) >= 2 else 0
        if bc_amount > 0 and stars_paid > 0:
            add_bc_and_log(
                message.from_user.id,
                bc_amount,
                "stars_topup",
                f"Stars ({stars_paid} XTR) evaziga +{bc_amount} BC",
            )
            balance, _, _, _ = get_user_info(message.from_user.id)
            await message.answer(
                f"To'lov tasdiqlandi ({stars_paid} ⭐)! Balansingizga **+{bc_amount} BC** qo'shildi.\n"
                f"Joriy balans: **{balance} BC**",
                parse_mode="Markdown",
                reply_markup=main_keyboard(message.from_user.id),
            )
    elif payload.startswith("nft:"):
        parts = payload.split(":")
        idx = int(parts[1]) if len(parts) >= 2 else -1
        nft_names = list(NFT_CATALOG.keys())
        if 0 <= idx < len(nft_names) and stars_paid > 0:
            nft_name = nft_names[idx]
            grant_nft_after_payment(message.from_user.id, nft_name, stars_paid)
            _, nft_count, _, _ = get_user_info(message.from_user.id)
            await message.answer(
                f"To'lov tasdiqlandi ({stars_paid} ⭐)! **{nft_name}** hisobingizga qo'shildi.\n"
                f"Jami NFTlaringiz: **{nft_count} ta**",
                parse_mode="Markdown",
                reply_markup=main_keyboard(message.from_user.id),
            )


@dp.message(F.web_app_data)
async def on_webapp_data(message: Message):
    ensure_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    raw = message.web_app_data.data
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        await message.answer("Mini App ma'lumotini o'qib bo'lmadi.", reply_markup=main_keyboard(message.from_user.id))
        return

    action = data.get("action")
    if action == "buy_nft":
        await message.answer(
            "Xarid faqat haqiqiy **Telegram Stars (XTR)** to'lovi tasdiqlangandan keyin amalga oshadi. "
            "Quyidagi tugma orqali NFT tanlang:",
            parse_mode="Markdown",
            reply_markup=nft_shop_keyboard(),
        )
    elif action == "get_balance":
        balance, nft_count, _, _ = get_user_info(message.from_user.id)
        await message.answer(
            f"Balansingiz: **{balance} BC**\nNFTlaringiz: **{nft_count} ta**",
            parse_mode="Markdown",
            reply_markup=main_keyboard(message.from_user.id),
        )
    else:
        await message.answer("Noma'lum amal qabul qilindi.", reply_markup=main_keyboard(message.from_user.id))


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
9
