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
ADMIN_ID = 6927901491  # আপনি অ্যাডমিন

# বটে ঢোকার আগে যে ২টি গ্রুপে জয়েন করতে হবে (বটকে অবশ্যই দুটিতে Admin করতে হবে)
REQUIRED_CHANNELS = [
    {
        "title": "গ্রুপ ১",
        "chat_id": -1001111111111,  # গ্রুপ ১-এর আসল -100... chat_id বসান
        "url": "https://t.me/+L5cEWdH3j80xNmNl",
    },
    {
        "title": "গ্রুপ ২",
        "chat_id": -1002222222222,  # গ্রুপ ২-এর আসল -100... chat_id বসান
        "url": "https://t.me/+hSkY77XJQgo0NjI1",
    },
]

DATA_FILE = "bot_panel_data.json"


def default_data() -> dict:
    return {
        "otp_group_id": -1002222222222,  # প্যানেল থেকে পরে চেঞ্জও করা যাবে
        "admin_commission": 0.0,         # আপনার মোট কমিশন
        "countries": {
            "bd": {
                "name": "🇧🇩 বাংলাদেশ (+880)",
                "user_rate": 5.0,
                "admin_comm": 2.0,
                "numbers": ["8801711000001", "8801811000002"],
            },
            "in": {
                "name": "🇮🇳 ভারত (+91)",
                "user_rate": 6.0,
                "admin_comm": 2.5,
                "numbers": ["919800000001", "919800000002"],
            },
            "us": {
                "name": "🇺🇸 যুক্তরাষ্ট্র (+1)",
                "user_rate": 8.0,
                "admin_comm": 3.0,
                "numbers": ["12025550101", "12025550102"],
            },
        },
        "users": {},           # uid -> {"username", "balance", "refers", "referred_by", "country"}
        "active_numbers": {},  # uid -> {"country", "number"}
        "withdraws": [],
    }


def load_data() -> dict:
    base = default_data()
    if not os.path.exists(DATA_FILE):
        return base
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        loaded = json.load(f)
    for k, v in base.items():
        if k not in loaded:
            loaded[k] = v
    return loaded


def save_data(data: dict) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


def ensure_user(data: dict, user_id: int, username: str = "") -> dict:
    uid = str(user_id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "username": username or "",
            "balance": 0.0,
            "refers": 0,
            "referred_by": None,
            "country": "bd",
        }
    elif username:
        data["users"][uid]["username"] = username
    return data["users"][uid]


def main_menu_kb(user_id: int) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton("📞 নাম্বার নিন", callback_data="take_number"),
            InlineKeyboardButton("🔄 নাম্বার চেঞ্জ", callback_data="change_number"),
        ],
        [
            InlineKeyboardButton("🌍 চেঞ্জ কান্ট্রি", callback_data="change_country"),
            InlineKeyboardButton("💰 ব্যালেন্স ও ID", callback_data="balance"),
        ],
        [
            InlineKeyboardButton("🔗 রেফার লিংক", callback_data="refer"),
            InlineKeyboardButton("💸 উইথড্র", callback_data="withdraw"),
        ],
    ]
    if is_admin(user_id):
        rows.append([InlineKeyboardButton("🎛️ নাম্বার প্যানেল (Admin)", callback_data="panel")])
    return InlineKeyboardMarkup(rows)


def panel_kb(data: dict) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("📥 নাম্বার পুল দেখুন / সেট করুন", callback_data="panel_pool")],
        [InlineKeyboardButton("📩 ওটিপি গ্রুপ সেট/চেঞ্জ করুন", callback_data="panel_otp_group")],
        [InlineKeyboardButton("💹 ইউজার রেট ও কমিশন সেট", callback_data="panel_rates")],
        [InlineKeyboardButton("⬅️ মূল মেনু", callback_data="back_main")],
    ]
    return InlineKeyboardMarkup(rows)


async def get_missing_channels(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> list:
    missing = []
    for ch in REQUIRED_CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=ch["chat_id"], user_id=user_id)
            if member.status not in ["member", "administrator", "creator"]:
                missing.append(ch)
        except Exception:
            missing.append(ch)
    return missing


def join_kb(missing: list) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(f"📢 {ch['title']} জয়েন করুন", url=ch["url"])] for ch in missing]
    rows.append([InlineKeyboardButton("✅ জয়েন করেছি (যাচাই)", callback_data="check_join")])
    return InlineKeyboardMarkup(rows)


def give_number_to_user(user_id: int, data: dict, force_new: bool = False) -> tuple[bool, str]:
    uid = str(user_id)
    u = data["users"][uid]
    c_code = u.get("country", "bd")
    if c_code not in data["countries"]:
        c_code = "bd"
        u["country"] = "bd"

    c_data = data["countries"][c_code]

    # আগে থেকে নাম্বার থাকলে এবং চেঞ্জ না চাইলে সেটাই দেখায়
    if not force_new and uid in data["active_numbers"]:
        curr = data["active_numbers"][uid]
        return True, (
            f"📱 *আপনার চলমান নাম্বার*\n"
            f"• দেশ: {c_data['name']}\n"
            f"• নাম্বার: `{curr['number']}`\n"
            f"• OTP রেট: *{c_data['user_rate']}*\n\n"
            f"কাজ শেষে OTP এলে কোডটি লিখে পাঠান।"
        )

    # পুরনো নাম্বার চেঞ্জ করলে চাইলে পুলে ফিরিয়ে দিতে পারেন বা বাদ দিতে পারেন
    if force_new and uid in data["active_numbers"]:
        old = data["active_numbers"].pop(uid)
        if old["country"] in data["countries"]:
            data["countries"][old["country"]]["numbers"].append(old["number"])

    if not c_data["numbers"]:
        return False, f"❌ *{c_data['name']}* কান্ট্রিতে এই মুহূর্তে কোনো নাম্বার নেই। '🌍 চেঞ্জ কান্ট্রি' চাপুন বা অ্যাডমিন প্যানেল থেকে নাম্বার যুক্ত করুন।"

    num = c_data["numbers"].pop(0)
    data["active_numbers"][uid] = {"country": c_code, "number": num}
    return True, (
        f"✅ *নতুন নাম্বার সেট হয়েছে*\n"
        f"• দেশ: {c_data['name']}\n"
        f"• নাম্বার: `{num}`\n"
        f"• OTP রেট: *{c_data['user_rate']}*\n\n"
        f"নাম্বার নিয়ে কাজ করুন এবং OTP পেলে কোডটি লিখে পাঠান।"
    )


async def send_otp_to_group(
    context: ContextTypes.DEFAULT_TYPE,
    data: dict,
    user_id: int,
    username: str,
    country_name: str,
    number: str,
    otp_code: str,
    comm_added: float,
) -> None:
    grp_id = data.get("otp_group_id")
    if not grp_id:
        return
    msg = (
        "📩 *নতুন OTP রিসিভ হয়েছে*\n"
        f"• দেশ: {country_name}\n"
        f"• নাম্বার: `{number}`\n"
        f"• OTP: `{otp_code}`\n"
        f"• ইউজার: `{user_id}` (@{username or 'N/A'})\n"
        f"• অ্যাডমিন কমিশন: `+{comm_added}`"
    )
    await context.bot.send_message(chat_id=grp_id, text=msg, parse_mode="Markdown")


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

    missing = await get_missing_channels(user.id, context)
    if missing:
        save_data(data)
        await update.message.reply_text(
            "⚠️ বটে ঢোকার আগে অনুগ্রহ করে নিচের গ্রুপগুলোতে জয়েন করুন:",
            reply_markup=join_kb(missing),
        )
        return

    _, num_msg = give_number_to_user(user.id, data, force_new=False)
    save_data(data)

    await update.message.reply_text(
        f"স্বাগতম, {user.first_name}! (ID: `{user.id}`)\n\n{num_msg}",
        parse_mode="Markdown",
        reply_markup=main_menu_kb(user.id),
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = load_data()
    u = ensure_user(data, user_id, query.from_user.username)

    if query.data == "check_join":
        missing = await get_missing_channels(user_id, context)
        if not missing:
            _, num_msg = give_number_to_user(user_id, data, force_new=False)
            save_data(data)
            await query.edit_message_text(
                f"✅ জয়েন যাচাই সম্পন্ন! বট স্টার্ট হয়েছে।\n\n{num_msg}",
                parse_mode="Markdown",
                reply_markup=main_menu_kb(user_id),
            )
        else:
            save_data(data)
            await query.answer("❌ এখনো সব গ্রুপে জয়েন সম্পন্ন হয়নি!", show_alert=True)
        return

    missing = await get_missing_channels(user_id, context)
    if missing:
        save_data(data)
        await query.edit_message_text(
            "⚠️ আগে প্রয়োজনীয় গ্রুপগুলোতে জয়েন করুন:",
            reply_markup=join_kb(missing),
        )
        return

    if query.data == "take_number":
        _, msg = give_number_to_user(user_id, data, force_new=False)
        context.user_data["awaiting_otp"] = True
        save_data(data)
        await query.edit_message_text(msg, parse_mode="Markdown", reply_markup=main_menu_kb(user_id))

    elif query.data == "change_number":
        _, msg = give_number_to_user(user_id, data, force_new=True)
        context.user_data["awaiting_otp"] = True
        save_data(data)
        await query.edit_message_text(msg, parse_mode="Markdown", reply_markup=main_menu_kb(user_id))

    elif query.data == "change_country":
        rows = [
            [InlineKeyboardButton(c["name"], callback_data=f"setcountry_{code}")]
            for code, c in data["countries"].items()
        ]
        rows.append([InlineKeyboardButton("⬅️ মূল মেনু", callback_data="back_main")])
        save_data(data)
        await query.edit_message_text("নতুন কান্ট্রি সিলেক্ট করুন:", reply_markup=InlineKeyboardMarkup(rows))

    elif query.data.startswith("setcountry_"):
        code = query.data.replace("setcountry_", "", 1)
        if code in data["countries"]:
            u["country"] = code
            # দেশ বদলালে নতুন দেশের নাম্বার অটো সেট করার চেষ্টা
            str(user_id)
            data["active_numbers"].pop(str(user_id), None)
            _, msg = give_number_to_user(user_id, data, force_new=False)
            context.user_data["awaiting_otp"] = True
            save_data(data)
            await query.edit_message_text(msg, parse_mode="Markdown", reply_markup=main_menu_kb(user_id))

    elif query.data == "balance":
        save_data(data)
        text = (
            f"💰 *ব্যালেন্স ও তথ্য*\n"
            f"• User ID: `{user_id}`\n"
            f"• ব্যালেন্স: *{u['balance']}*\n"
            f"• মোট রেফার: *{u['refers']}*"
        )
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menu_kb(user_id))

    elif query.data == "refer":
        save_data(data)
        ref_link = f"https://t.me/{context.bot.username}?start=ref_{user_id}"
        await query.edit_message_text(
            f"🔗 *আপনার রেফার লিংক:*\n`{ref_link}`",
            parse_mode="Markdown",
            reply_markup=main_menu_kb(user_id),
        )

    elif query.data == "withdraw":
        context.user_data["awaiting_withdraw"] = True
        save_data(data)
        await query.edit_message_text(
            "💸 উইথড্র করতে পরিমাণ ও নাম্বার লিখুন\n(উদাহরণ: `50 - 017XXXXXXXX`)।",
            parse_mode="Markdown",
        )

    elif query.data == "panel" and is_admin(user_id):
        save_data(data)
        pool_summary = "\n".join(
            f"• {c['name']}: *{len(c['numbers'])}* টি নাম্বার | Rate: `{c['user_rate']}` | Comm: `{c['admin_comm']}`"
            for c in data["countries"].values()
        )
        text = (
            "🎛️ *নাম্বার প্যানেল (Admin)*\n\n"
            f"{pool_summary}\n\n"
            f"• OTP Group ID: `{data.get('otp_group_id')}`\n"
            f"• আপনার মোট কমিশন: *{data.get('admin_commission', 0.0)}*"
        )
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=panel_kb(data))

    elif query.data == "panel_pool" and is_admin(user_id):
        context.user_data["admin_step"] = "add_numbers"
        save_data(data)
        await query.edit_message_text(
            "📥 *নাম্বার পুলে যুক্ত করুন*\n"
            "কান্ট্রি কোড (`bd`, `in`, `us`) দিয়ে নাম্বারগুলো কমা বা স্পেস দিয়ে লিখুন:\n"
            "উদাহরণ: `bd 8801700000001, 8801700000002`",
            parse_mode="Markdown",
        )

    elif query.data == "panel_otp_group" and is_admin(user_id):
        context.user_data["admin_step"] = "set_otp_group"
        save_data(data)
        await query.edit_message_text(
            "📩 *ওটিপি গ্রুপ সেট/চেঞ্জ করুন*\n"
            "যে গ্রুপে OTP যাবে সেটির `-100...` চ্যাট আইডি লিখুন:\n"
            "উদাহরণ: `-1001234567890`",
            parse_mode="Markdown",
        )

    elif query.data == "panel_rates" and is_admin(user_id):
        context.user_data["admin_step"] = "set_rates"
        save_data(data)
        await query.edit_message_text(
            "💹 *ইউজার রেট ও অ্যাডমিন কমিশন সেট করুন*\n"
            "ফরম্যাট: `<country_code> <user_rate> <admin_comm>`\n"
            "উদাহরণ: `bd 5.0 2.0`",
            parse_mode="Markdown",
        )

    elif query.data == "back_main":
        save_data(data)
        await query.edit_message_text("মূল মেনু:", reply_markup=main_menu_kb(user_id))


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    uid = str(user.id)
    text_in = update.message.text.strip()
    data = load_data()
    u = ensure_user(data, user.id, user.username)

    # অ্যাডমিন প্যানেল ইনপুট হ্যান্ডলিং
    if is_admin(user.id) and context.user_data.get("admin_step"):
        step = context.user_data.pop("admin_step")

        if step == "add_numbers":
            parts = text_in.split(maxsplit=1)
            if len(parts) == 2 and parts[0].lower() in data["countries"]:
                c_code = parts[0].lower()
                raw_nums = [n.strip() for n in parts[1].replace("\n", ",").split(",") if n.strip()]
                data["countries"][c_code]["numbers"].extend(raw_nums)
                save_data(data)
                await update.message.reply_text(
                    f"✅ *{data['countries'][c_code]['name']}* পুলে `{len(raw_nums)}` টি নাম্বার যুক্ত হয়েছে।",
                    parse_mode="Markdown",
                    reply_markup=panel_kb(data),
                )
                return

        elif step == "set_otp_group":
            try:
                grp_id = int(text_in)
                data["otp_group_id"] = grp_id
                save_data(data)
                await update.message.reply_text(
                    f"✅ OTP গ্রুপ ID আপডেট হয়েছে: `{grp_id}`",
                    parse_mode="Markdown",
                    reply_markup=panel_kb(data),
                )
                return
            except ValueError:
                pass

        elif step == "set_rates":
            parts = text_in.split()
            if len(parts) == 3 and parts[0].lower() in data["countries"]:
                c_code = parts[0].lower()
                try:
                    u_rate = float(parts[1])
                    a_comm = float(parts[2])
                    data["countries"][c_code]["user_rate"] = u_rate
                    data["countries"][c_code]["admin_comm"] = a_comm
                    save_data(data)
                    await update.message.reply_text(
                        f"✅ *{data['countries'][c_code]['name']}* আপডেট হয়েছে — User Rate: `{u_rate}`, Admin Commission: `{a_comm}`",
                        parse_mode="Markdown",
                        reply_markup=panel_kb(data),
                    )
                    return
                except ValueError:
                    pass

        save_data(data)
        await update.message.reply_text("❌ সঠিক ফরম্যাটে লিখুন।", reply_markup=panel_kb(data))
        return

    # OTP জমা দিলে ব্যালেন্স, অ্যাডমিন কমিশন ও ওটিপি গ্রুপে পাঠানো
    if context.user_data.get("awaiting_otp"):
        context.user_data["awaiting_otp"] = False
        active = data["active_numbers"].pop(uid, None)
        if active and active["country"] in data["countries"]:
            c_info = data["countries"][active["country"]]
            u_rate = c_info["user_rate"]
            a_comm = c_info["admin_comm"]
            u["balance"] += u_rate
            data["admin_commission"] = data.get("admin_commission", 0.0) + a_comm
            save_data(data)

            await send_otp_to_group(
                context,
                data,
                user.id,
                user.username or "",
                c_info["name"],
                active["number"],
                text_in,
                a_comm,
            )
            await update.message.reply_text(
                f"✅ OTP গ্রহণ করা হয়েছে!\n"
                f"• আপনার ব্যালেন্সে যোগ হয়েছে: `+{u_rate}`\n"
                f"• OTP নির্ধারিত গ্রুপে পাঠানো হয়েছে।",
                parse_mode="Markdown",
                reply_markup=main_menu_kb(user.id),
            )
            return

    # উইথড্র রিকোয়েস্ট
    if context.user_data.get("awaiting_withdraw"):
        context.user_data["awaiting_withdraw"] = False
        data["withdraws"].append({"user_id": user.id, "username": user.username, "request": text_in})
        save_data(data)
        await update.message.reply_text("✅ আপনার উইথড্র রিকোয়েস্ট গ্রহণ করা হয়েছে।", reply_markup=main_menu_kb(user.id))
        if ADMIN_ID:
            try:
                await context.bot.send_message(
                    chat_id=ADMIN_ID,
                    text=f"📩 *নতুন উইথড্র*\nUser: `{user.id}` (@{user.username or 'N/A'})\nতথ্য: `{text_in}`",
                    parse_mode="Markdown",
                )
            except Exception:
                pass
        return

    save_data(data)


def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("S2K Number Bot চালু হয়েছে...")
    app.run_polling()


if __name__ == "__main__":
    main()
