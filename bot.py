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

REQUIRED_CHANNELS = [
    {
        "title": "S2K_Mathode_chanel",
        "chat_id": -1005887565414,
        "url": "https://t.me/+L5cEWdH3j80xNmNl",
    },
    {
        "title": "S2K_OTP _CODE🥰",
        "chat_id": -1005929337251,
        "url": "https://t.me/+hSkY77XJQgo0NjI1",
    },
]

DB_FILE = "s2k_panel_real.json"


def init_db() -> dict:
    return {
        "otp_group_id": -1005929337251,
        "admin_commission": 0.0,
        "total_otps": 0,
        "countries": {
            "bd": {
                "name": "🇧🇩 Bangladesh (+880)",
                "service": "FB / IG / TikTok",
                "rate": 5.0,
                "comm": 2.0,
                "numbers": [],
            },
            "in": {
                "name": "🇮🇳 India (+91)",
                "service": "FB / IG / TikTok",
                "rate": 6.0,
                "comm": 2.5,
                "numbers": [],
            },
            "us": {
                "name": "🇺🇸 USA (+1)",
                "service": "FB / IG / TikTok",
                "rate": 8.0,
                "comm": 3.0,
                "numbers": [],
            },
        },
        "users": {},
        "active": {},
        "withdraws": [],
    }


def load_db() -> dict:
    base = init_db()
    if not os.path.exists(DB_FILE):
        return base
    with open(DB_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in base.items():
        if k not in data:
            data[k] = v
    return data


def save_db(data: dict) -> None:
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_admin(uid: int) -> bool:
    return uid == ADMIN_ID


def ensure_user(data: dict, uid: int, username: str = "") -> dict:
    sid = str(uid)
    if sid not in data["users"]:
        data["users"][sid] = {
            "username": username or "",
            "balance": 0.0,
            "otps": 0,
            "refers": 0,
            "ref_by": None,
            "country": "bd",
        }
    elif username:
        data["users"][sid]["username"] = username
    return data["users"][sid]


def main_kb(uid: int, has_num: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton("📱 Get Number", callback_data="u_get"),
            InlineKeyboardButton("🔄 Change Number", callback_data="u_chg"),
        ],
        [
            InlineKeyboardButton("🌍 Select Country", callback_data="u_country"),
            InlineKeyboardButton("💰 Balance", callback_data="u_bal"),
        ],
    ]
    if has_num:
        rows.append([InlineKeyboardButton("📩 Submit OTP", callback_data="u_otp")])
    rows.append(
        [
            InlineKeyboardButton("🔗 Refer Link", callback_data="u_ref"),
            InlineKeyboardButton("💸 Withdraw", callback_data="u_wd"),
        ]
    )
    if is_admin(uid):
        rows.append([InlineKeyboardButton("🎛️ Admin Number Panel", callback_data="a_panel")])
    return InlineKeyboardMarkup(rows)


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("➕ Add Numbers", callback_data="a_add")],
            [InlineKeyboardButton("📋 View Stock", callback_data="a_stock")],
            [InlineKeyboardButton("💵 Set Rate & Comm", callback_data="a_rate")],
            [InlineKeyboardButton("🌍 Add Country", callback_data="a_addc")],
            [InlineKeyboardButton("🗑️ Clear Pool", callback_data="a_clr")],
            [InlineKeyboardButton("⬅️ Main Menu", callback_data="u_back")],
        ]
    )


async def check_missing(uid: int, context: ContextTypes.DEFAULT_TYPE) -> list:
    missing = []
    for ch in REQUIRED_CHANNELS:
        try:
            m = await context.bot.get_chat_member(chat_id=ch["chat_id"], user_id=uid)
            if m.status not in ["member", "administrator", "creator"]:
                missing.append(ch)
        except Exception:
            missing.append(ch)
    return missing


def join_kb(missing: list) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(f"Join {ch['title']}", url=ch["url"])] for ch in missing]
    rows.append([InlineKeyboardButton("✅ Joined", callback_data="u_verify")])
    return InlineKeyboardMarkup(rows)


def take_number(uid: int, data: dict, rotate: bool = False) -> tuple[bool, str]:
    sid = str(uid)
    u = data["users"][sid]
    cc = u.get("country", "bd")
    if cc not in data["countries"]:
        cc = "bd"
        u["country"] = "bd"
    c = data["countries"][cc]

    if not rotate and sid in data["active"]:
        cur = data["active"][sid]
        return True, (
            f"📱 *Active Number*\n"
            f"• Country: {c['name']}\n"
            f"• Number: `{cur['number']}`\n"
            f"• User Rate: *{c['rate']}*\n"
            f"• Support: {c.get('service', 'FB / IG / TikTok')}"
        )

    if rotate and sid in data["active"]:
        old = data["active"].pop(sid)
        if old["country"] in data["countries"]:
            data["countries"][old["country"]]["numbers"].append(old["number"])

    if not c["numbers"]:
        return False, (
            f"❌ *{c['name']}* পুলে এখন কোনো নাম্বার নেই।\n"
            f"অ্যাডমিন প্যানেল থেকে নাম্বার যোগ করুন অথবা অন্য কান্ট্রি দেখুন।"
        )

    num = c["numbers"].pop(0)
    data["active"][sid] = {"country": cc, "number": num}
    return True, (
        f"✅ *New Number Assigned*\n"
        f"• Country: {c['name']}\n"
        f"• Number: `{num}`\n"
        f"• User Rate: *{c['rate']}*\n"
        f"• Support: {c.get('service', 'FB / IG / TikTok')}\n\n"
        f"OTP পেলে *Submit OTP* চাপুন।"
    )


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    data = load_db()
    u = ensure_user(data, user.id, user.username)

    if context.args and u["ref_by"] is None:
        arg = context.args[0]
        if arg.startswith("ref_"):
            ref_id = arg.replace("ref_", "", 1)
            if ref_id != str(user.id) and ref_id in data["users"]:
                u["ref_by"] = ref_id
                data["users"][ref_id]["refers"] += 1
                data["users"][ref_id]["balance"] += 10.0

    missing = await check_missing(user.id, context)
    if missing:
        save_db(data)
        await update.message.reply_text(
            "⚠️ বট চালু করতে নিচের ২টি গ্রুপে জয়েন করুন:",
            reply_markup=join_kb(missing),
        )
        return

    _, msg = take_number(user.id, data, rotate=False)
    save_db(data)
    await update.message.reply_text(
        f"স্বাগতম, *{user.first_name}* (`{user.id}`)\n\n{msg}",
        parse_mode="Markdown",
        reply_markup=main_kb(user.id, str(user.id) in data["active"]),
    )


async def cb_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    sid = str(uid)
    data = load_db()
    u = ensure_user(data, uid, q.from_user.username)

    if q.data == "u_verify":
        missing = await check_missing(uid, context)
        if missing:
            save_db(data)
            await q.answer("❌ এখনো ২টি গ্রুপে জয়েন করা হয়নি!", show_alert=True)
            return
        _, msg = take_number(uid, data, rotate=False)
        save_db(data)
        await q.edit_message_text(
            f"✅ ভেরিফাইড!\n\n{msg}",
            parse_mode="Markdown",
            reply_markup=main_kb(uid, sid in data["active"]),
        )
        return

    missing = await check_missing(uid, context)
    if missing:
        save_db(data)
        await q.edit_message_text("⚠️ আগে ২টি গ্রুপে জয়েন করুন:", reply_markup=join_kb(missing))
        return

    if q.data == "u_get":
        _, msg = take_number(uid, data, rotate=False)
        save_db(data)
        await q.edit_message_text(msg, parse_mode="Markdown", reply_markup=main_kb(uid, sid in data["active"]))

    elif q.data == "u_chg":
        _, msg = take_number(uid, data, rotate=True)
        save_db(data)
        await q.edit_message_text(msg, parse_mode="Markdown", reply_markup=main_kb(uid, sid in data["active"]))

    elif q.data == "u_country":
        rows = []
        for code, c in data["countries"].items():
            rows.append(
                [
                    InlineKeyboardButton(
                        f"{c['name']} | Stock: {len(c['numbers'])} | Rate: {c['rate']}",
                        callback_data=f"u_setc_{code}",
                    )
                ]
            )
        rows.append([InlineKeyboardButton("⬅️ Main Menu", callback_data="u_back")])
        save_db(data)
        await q.edit_message_text("কান্ট্রি সিলেক্ট করুন:", reply_markup=InlineKeyboardMarkup(rows))

    elif q.data.startswith("u_setc_"):
        cc = q.data.replace("u_setc_", "", 1)
        if cc in data["countries"]:
            u["country"] = cc
            data["active"].pop(sid, None)
            _, msg = take_number(uid, data, rotate=False)
            save_db(data)
            await q.edit_message_text(msg, parse_mode="Markdown", reply_markup=main_kb(uid, sid in data["active"]))

    elif q.data == "u_otp":
        if sid not in data["active"]:
            save_db(data)
            await q.answer("আগে একটি নাম্বার নিন!", show_alert=True)
            return
        context.user_data["step"] = "wait_otp"
        save_db(data)
        await q.edit_message_text("📩 প্রাপ্ত OTP কোডটি লিখে পাঠান:")

    elif q.data == "u_bal":
        save_db(data)
        await q.edit_message_text(
            f"💰 *Balance & Stats*\n"
            f"• User ID: `{uid}`\n"
            f"• Balance: *{u['balance']}*\n"
            f"• Completed OTPs: *{u['otps']}*\n"
            f"• Refers: *{u['refers']}*",
            parse_mode="Markdown",
            reply_markup=main_kb(uid, sid in data["active"]),
        )

    elif q.data == "u_ref":
        save_db(data)
        link = f"https://t.me/{context.bot.username}?start=ref_{uid}"
        await q.edit_message_text(
            f"🔗 *Your Referral Link:*\n`{link}`",
            parse_mode="Markdown",
            reply_markup=main_kb(uid, sid in data["active"]),
        )

    elif q.data == "u_wd":
        context.user_data["step"] = "wait_wd"
        save_db(data)
        await q.edit_message_text(
            "💸 উইথড্র অ্যামাউন্ট ও পেমেন্ট নাম্বার লিখুন\n(যেমন: `50 017XXXXXXXX`)",
            parse_mode="Markdown",
        )

    elif q.data == "a_panel" and is_admin(uid):
        save_db(data)
        lines = []
        for code, c in data["countries"].items():
            lines.append(
                f"• `{code}` — {c['name']}: *{len(c['numbers'])}* nos | User: `{c['rate']}` | Admin: `{c['comm']}`"
            )
        await q.edit_message_text(
            "🎛️ *Admin Number Panel*\n\n"
            + "\n".join(lines)
            + f"\n\n• Total OTPs: *{data.get('total_otps', 0)}*"
            + f"\n• Admin Commission Earned: *{data.get('admin_commission', 0.0)}*"
            + f"\n• OTP Group: `{data['otp_group_id']}`",
            parse_mode="Markdown",
            reply_markup=admin_panel_kb(),
        )

    elif q.data == "a_add" and is_admin(uid):
        context.user_data["step"] = "adm_add_nums"
        save_db(data)
        await q.edit_message_text(
            "➕ *নাম্বার যোগ করুন*\n"
            "কান্ট্রি কোড (`bd`, `in`, `us`) দিয়ে নাম্বারগুলো কমা বা নতুন লাইনে লিখুন:\n"
            "`bd 01712345678, 01812345678`",
            parse_mode="Markdown",
        )

    elif q.data == "a_stock" and is_admin(uid):
        save_db(data)
        parts = []
        for code, c in data["countries"].items():
            nums_preview = ", ".join(c["numbers"][:15]) if c["numbers"] else "Empty"
            parts.append(f"*{c['name']}* (`{code}`) — `{len(c['numbers'])}` টি:\n`{nums_preview}`")
        await q.edit_message_text(
            "📋 *Current Number Stock*\n\n" + "\n\n".join(parts),
            parse_mode="Markdown",
            reply_markup=admin_panel_kb(),
        )

    elif q.data == "a_rate" and is_admin(uid):
        context.user_data["step"] = "adm_set_rate"
        save_db(data)
        await q.edit_message_text(
            "💵 *User Rate ও Admin Commission সেট করুন*\n"
            "ফরম্যাট: `<code> <user_rate> <admin_commission>`\n"
            "উদাহরণ: `bd 5.0 2.0`",
            parse_mode="Markdown",
        )

    elif q.data == "a_addc" and is_admin(uid):
        context.user_data["step"] = "adm_add_country"
        save_db(data)
        await q.edit_message_text(
            "🌍 *নতুন কান্ট্রি যোগ করুন*\n"
            "ফরম্যাট: `<code> <rate> <comm> <Country Label>`\n"
            "উদাহরণ: `id 7.0 2.5 🇮🇩 Indonesia (+62)`",
            parse_mode="Markdown",
        )

    elif q.data == "a_clr" and is_admin(uid):
        context.user_data["step"] = "adm_clr_pool"
        save_db(data)
        await q.edit_message_text(
            "🗑️ কোন কান্ট্রির নাম্বার পুল খালি করবেন? কোড লিখুন (যেমন `bd`, `in`, `us`):",
            parse_mode="Markdown",
        )

    elif q.data == "u_back":
        save_db(data)
        await q.edit_message_text("মূল মেনু:", reply_markup=main_kb(uid, sid in data["active"]))


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    uid = user.id
    sid = str(uid)
    txt = update.message.text.strip()
    data = load_db()
    u = ensure_user(data, uid, user.username)
    step = context.user_data.get("step")

    if is_admin(uid) and step in ["adm_add_nums", "adm_set_rate", "adm_add_country", "adm_clr_pool"]:
        context.user_data.pop("step", None)

        if step == "adm_add_nums":
            parts = txt.split(maxsplit=1)
            if len(parts) == 2 and parts[0].lower() in data["countries"]:
                cc = parts[0].lower()
                nums = [x.strip() for x in parts[1].replace("\n", ",").split(",") if x.strip()]
                data["countries"][cc]["numbers"].extend(nums)
                save_db(data)
                await update.message.reply_text(
                    f"✅ *{data['countries'][cc]['name']}* এ `{len(nums)}` টি নাম্বার যুক্ত হয়েছে।",
                    parse_mode="Markdown",
                    reply_markup=admin_panel_kb(),
                )
                return

        elif step == "adm_set_rate":
            parts = txt.split()
            if len(parts) == 3 and parts[0].lower() in data["countries"]:
                cc = parts[0].lower()
                try:
                    r = float(parts[1])
                    cm = float(parts[2])
                    data["countries"][cc]["rate"] = r
                    data["countries"][cc]["comm"] = cm
                    save_db(data)
                    await update.message.reply_text(
                        f"✅ *{data['countries'][cc]['name']}* আপডেট হয়েছে — User Rate: `{r}`, Admin Comm: `{cm}`",
                        parse_mode="Markdown",
                        reply_markup=admin_panel_kb(),
                    )
                    return
                except ValueError:
                    pass

        elif step == "adm_add_country":
            parts = txt.split(maxsplit=3)
            if len(parts) == 4:
                cc = parts[0].lower()
                try:
                    r = float(parts[1])
                    cm = float(parts[2])
                    cname = parts[3].strip()
                    data["countries"][cc] = {
                        "name": cname,
                        "service": "FB / IG / TikTok",
                        "rate": r,
                        "comm": cm,
                        "numbers": [],
                    }
                    save_db(data)
                    await update.message.reply_text(
                        f"✅ নতুন কান্ট্রি `{cc}` ({cname}) যুক্ত হয়েছে।",
                        parse_mode="Markdown",
                        reply_markup=admin_panel_kb(),
                    )
                    return
                except ValueError:
                    pass

        elif step == "adm_clr_pool":
            cc = txt.lower()
            if cc in data["countries"]:
                data["countries"][cc]["numbers"].clear()
                save_db(data)
                await update.message.reply_text(
                    f"✅ *{data['countries'][cc]['name']}* এর নাম্বার পুল ক্লিয়ার করা হয়েছে।",
                    parse_mode="Markdown",
                    reply_markup=admin_panel_kb(),
                )
                return

        save_db(data)
        await update.message.reply_text("❌ সঠিক ফরম্যাটে লিখুন।", reply_markup=admin_panel_kb())
        return

    if step == "wait_otp":
        context.user_data.pop("step", None)
        act = data["active"].pop(sid, None)
        if act and act["country"] in data["countries"]:
            c = data["countries"][act["country"]]
            u["balance"] += c["rate"]
            u["otps"] += 1
            data["total_otps"] = data.get("total_otps", 0) + 1
            data["admin_commission"] = data.get("admin_commission", 0.0) + c["comm"]
            save_db(data)

            await context.bot.send_message(
                chat_id=data["otp_group_id"],
                text=(
                    f"📩 *OTP Received*\n"
                    f"• Country: {c['name']}\n"
                    f"• Number: `{act['number']}`\n"
                    f"• OTP: `{txt}`\n"
                    f"• User: `{uid}` (@{user.username or 'N/A'})\n"
                    f"• User Earned: `+{c['rate']}`\n"
                    f"• Admin Comm: `+{c['comm']}`"
                ),
                parse_mode="Markdown",
            )
            await update.message.reply_text(
                f"✅ OTP গ্রহণ করা হয়েছে!\n• আপনার ব্যালেন্সে যোগ হয়েছে: `+{c['rate']}`",
                parse_mode="Markdown",
                reply_markup=main_kb(uid, sid in data["active"]),
            )
            return

    if step == "wait_wd":
        context.user_data.pop("step", None)
        data["withdraws"].append({"uid": uid, "username": user.username, "info": txt})
        save_db(data)
        await update.message.reply_text(
            "✅ উইথড্র রিকোয়েস্ট অ্যাডমিনের কাছে পাঠানো হয়েছে।",
            reply_markup=main_kb(uid, sid in data["active"]),
        )
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"💸 *Withdraw Request*\n• User: `{uid}` (@{user.username or 'N/A'})\n• Info: `{txt}`",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return

    save_db(data)


def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(cb_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("S2K Number Bot Running...")
    app.run_polling()


if __name__ == "__main__":
    main()
