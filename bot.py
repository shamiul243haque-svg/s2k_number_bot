import json
import os
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

BOT_TOKEN = "9166888933:AAEZb0YJDEAgzlPUiRqTKjOQmVUY7KBDdg0"
ADMIN_ID = 6927901491
REQUIRED_CHANNEL = ""
DATA_FILE = "users_data.json"

COUNTRY_INFO = {
    "bd": "🇧🇩 বাংলাদেশ (+880) — Gate 01 | স্ট্যাটাস: সক্রিয়",
    "in": "🇮🇳 ভারত (+91) — Gate 02 | স্ট্যাটাস: সীমিত",
    "us": "🇺🇸 যুক্তরাষ্ট্র (+1) — Gate 03 | স্ট্যাটাস: সক্রিয়",
}


def load_data() -> dict:
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "withdraws": []}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data: dict) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def ensure_user(data: dict, user_id: int, username: str = "") -> dict:
    uid = str(user_id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "username": username or "",
            "balance": 0.0,
            "refers": 0,
            "referred_by": None,
        }
    elif username:
        data["users"][uid]["username"] = username
    return data["users"][uid]


def main_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("💰 ব্যালেন্স ও ID", callback_data="balance"),
            InlineKeyboardButton("🔗 রেফার লিংক", callback_data="refer"),
        ],
        [
            InlineKeyboardButton("🌍 কান্ট্রি ও গেট", callback_data="countries"),
            InlineKeyboardButton("💸 উইথড্র", callback_data="withdraw"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


async def is_joined_channel(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not REQUIRED_CHANNEL:
        return True
    try:
        member = await context.bot.get_chat_member(
            chat_id=f"@{REQUIRED_CHANNEL}", user_id=user_id
        )
        return member.status in ["member", "administrator", "creator"]
    except Exception:
        return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    data = load_data()
    u = ensure_user(data, user.id, user.username)

    if context.args and u["referred_by"] is None:
        arg = context.args[0]
        if arg.startswith("ref_"):
            ref_id = arg.replace("ref_", "", 1)
            if ref_id != str(user.id) and ref_id in data["users"]:
                u["referred_by"] = ref_id
                data["users"][ref_id]["refers"] += 1
                data["users"][ref_id]["balance"] += 10.0
                try:
                    await context.bot.send_message(
                        chat_id=int(ref_id),
                        text="🎉 নতুন রেফার যুক্ত হয়েছে! আপনার ব্যালেন্সে +10 যোগ করা হয়েছে।",
                    )
                except Exception:
                    pass

    save_data(data)

    if REQUIRED_CHANNEL and not await is_joined_channel(user.id, context):
        join_btn = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "📢 চ্যানেলে জয়েন করুন",
                        url=f"https://t.me/{REQUIRED_CHANNEL}",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "✅ জয়েন করেছি (যাচাই)", callback_data="check_join"
                    )
                ],
            ]
        )
        await update.message.reply_text(
            "বট ব্যবহার করার আগে অনুগ্রহ করে আমাদের চ্যানেলে জয়েন করুন।",
            reply_markup=join_btn,
        )
        return

    await update.message.reply_text(
        f"স্বাগতম, {user.first_name}!\nআপনার User ID: `{user.id}`\nনিচের বাটন থেকে অপশন বেছে নিন:",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = load_data()
    u = ensure_user(data, user_id, query.from_user.username)
    save_data(data)

    if query.data == "check_join":
        if await is_joined_channel(user_id, context):
            await query.edit_message_text(
                "✅ জয়েন যাচাই সম্পন্ন হয়েছে! নিচের মেনু ব্যবহার করুন:",
                reply_markup=main_menu_keyboard(),
            )
        else:
            await query.answer("এখনও চ্যানেলে জয়েন দেখা যাচ্ছে না!", show_alert=True)

    elif query.data == "balance":
        text = (
            f"👤 *আপনার তথ্য*\n"
            f"• User ID: `{user_id}`\n"
            f"• ব্যালেন্স: *{u['balance']}*\n"
            f"• মোট রেফার: *{u['refers']}*"
        )
        await query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=main_menu_keyboard()
        )

    elif query.data == "refer":
        bot_username = context.bot.username
        ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
        text = (
            f"🔗 *আপনার রেফার লিংক:*\n`{ref_link}`\n\n"
            f"এই লিংক দিয়ে কেউ জয়েন করলে আপনার রেফার ও ব্যালেন্স আপডেট হবে।"
        )
        await query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=main_menu_keyboard()
        )

    elif query.data == "countries":
        kb = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("🇧🇩 বাংলাদেশ (+880)", callback_data="ct_bd")],
                [InlineKeyboardButton("🇮🇳 ভারত (+91)", callback_data="ct_in")],
                [InlineKeyboardButton("🇺🇸 যুক্তরাষ্ট্র (+1)", callback_data="ct_us")],
                [InlineKeyboardButton("⬅️ মূল মেনু", callback_data="back_main")],
            ]
        )
        await query.edit_message_text(
            "দেশ বা কান্ট্রি কোড সিলেক্ট করুন:", reply_markup=kb
        )

    elif query.data.startswith("ct_"):
        code = query.data.replace("ct_", "", 1)
        info = COUNTRY_INFO.get(code, "তথ্য পাওয়া যায়নি।")
        await query.edit_message_text(
            f"📌 *তথ্য:*\n{info}",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )

    elif query.data == "withdraw":
        context.user_data["awaiting_withdraw"] = True
        await query.edit_message_text(
            "💸 উইথড্র করতে চাইলে পরিমাণ ও রিসিভিং তথ্য লিখে পাঠান\n(উদাহরণ: `50 - 017XXXXXXXX`)।",
            parse_mode="Markdown",
        )

    elif query.data == "back_main":
        await query.edit_message_text(
            "মূল মেনু:", reply_markup=main_menu_keyboard()
        )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.user_data.get("awaiting_withdraw"):
        context.user_data["awaiting_withdraw"] = False
        user = update.effective_user
        req_text = update.message.text.strip()

        data = load_data()
        data["withdraws"].append(
            {"user_id": user.id, "username": user.username, "request": req_text}
        )
        save_data(data)

        await update.message.reply_text(
            "✅ আপনার উইথড্র রিকোয়েস্ট গ্রহণ করা হয়েছে।",
            reply_markup=main_menu_keyboard(),
        )

        if ADMIN_ID:
            try:
                await context.bot.send_message(
                    chat_id=ADMIN_ID,
                    text=(
                        f"📩 *নতুন উইথড্র রিকোয়েস্ট*\n"
                        f"User ID: `{user.id}` (@{user.username or 'N/A'})\n"
                        f"বিস্তারিত: `{req_text}`"
                    ),
                    parse_mode="Markdown",
                )
            except Exception:
                pass


def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("বট চালু হয়েছে...")
    app.run_polling()


if __name__ == "__main__":
    main()
