import os
import json
import asyncio
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
USERS_FILE = "users.json"

if not os.path.exists(USERS_FILE):
    with open(USERS_FILE, "w") as f:
        json.dump({}, f)

def load_users():
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(data):
    with open(USERS_FILE, "w") as f:
        json.dump(data, f, indent=2)

def get_user_channels(user_id):
    file = f"channels_{user_id}.json"
    if not os.path.exists(file):
        with open(file, "w") as f:
            json.dump([], f)
    with open(file, "r") as f:
        return json.load(f)

def save_user_channels(user_id, channels):
    with open(f"channels_{user_id}.json", "w") as f:
        json.dump(channels, f, indent=2)

def is_subscribed(user_id):
    users = load_users()
    if str(user_id) not in users:
        return False
    expiry = datetime.strptime(users[str(user_id)]["expiry"], "%Y-%m-%d")
    return datetime.now() <= expiry

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة مشترك", callback_data="add_user")],
        [InlineKeyboardButton("📋 عرض المشتركين", callback_data="list_users")],
        [InlineKeyboardButton("📊 عدد المشتركين", callback_data="count_users")]
    ])

def user_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة قناة", callback_data="add_channel")],
        [InlineKeyboardButton("📋 قنواتي", callback_data="my_channels")],
        [InlineKeyboardButton("📤 نشر الآن", callback_data="post")],
        [InlineKeyboardButton("⏳ اشتراكي", callback_data="subscription")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id == ADMIN_ID:
        await update.message.reply_text("👑 لوحة الأدمن", reply_markup=admin_menu())
        return

    if not is_subscribed(user_id):
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("💰 اشترك الآن", callback_data="subscribe")]
        ])
        await update.message.reply_text("🚫 اشتراكك غير مفعل.", reply_markup=keyboard)
        return

    await update.message.reply_text("💎 لوحة المشترك", reply_markup=user_menu())

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data
    users = load_users()

    if user_id == ADMIN_ID:

        if data == "add_user":
            context.user_data["action"] = "add_user"
            await query.edit_message_text("ارسل بالشكل:\nID عدد_الأيام")

        elif data == "list_users":
            text = ""
            for uid, info in users.items():
                text += f"{uid} - ينتهي: {info['expiry']}\n"
            await query.edit_message_text(text or "لا يوجد", reply_markup=admin_menu())

        elif data == "count_users":
            await query.edit_message_text(f"عدد المشتركين: {len(users)}", reply_markup=admin_menu())

    else:

        if data == "subscribe":
            await query.edit_message_text(
                "💎 للاشتراك في البوت:\n\n"
                "💰 فودافون كاش:\n"
                "01002328342\n\n"
                "🪙 USDT (Binance):\n"
                "0x7b1f5c923f66a3e6628b38d12963a4c0b3c9fa2d\n\n"
                "📸 بعد التحويل أرسل صورة التحويل هنا.\n\n"
                "📩 تواصل مع المطور:\n"
                "@A_H891"
            )
            return

        if not is_subscribed(user_id):
            await query.edit_message_text("🚫 اشتراكك انتهى.")
            return

        if data == "add_channel":
            context.user_data["action"] = "add_channel"
            await query.edit_message_text("ارسل @channelusername")

        elif data == "my_channels":
            ch = get_user_channels(user_id)
            await query.edit_message_text("\n".join(ch) or "لا يوجد", reply_markup=user_menu())

        elif data == "subscription":
            expiry = users[str(user_id)]["expiry"]
            await query.edit_message_text(f"ينتهي في: {expiry}", reply_markup=user_menu())

        elif data == "post":
            context.user_data["action"] = "post"
            await query.edit_message_text("ارسل الرسالة أو الصورة للنشر")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    action = context.user_data.get("action")
    users = load_users()

    if user_id == ADMIN_ID and action == "add_user":
        uid, days = update.message.text.split()
        expiry = (datetime.now() + timedelta(days=int(days))).strftime("%Y-%m-%d")
        users[uid] = {"expiry": expiry}
        save_users(users)
        await update.message.reply_text("✅ تم إضافة المشترك", reply_markup=admin_menu())
        context.user_data["action"] = None
        return

    if not is_subscribed(user_id):

        if update.message.photo:
            await context.bot.send_photo(
                ADMIN_ID,
                update.message.photo[-1].file_id,
                caption=f"📥 طلب اشتراك جديد\nID: {user_id}"
            )
            await update.message.reply_text("✅ تم إرسال طلبك للمراجعة.")
        return

    if action == "add_channel":
        channels = get_user_channels(user_id)
        channels.append(update.message.text.strip())
        save_user_channels(user_id, channels)
        await update.message.reply_text("✅ تمت إضافة القناة", reply_markup=user_menu())
        context.user_data["action"] = None
        return

    if action == "post":
        channels = get_user_channels(user_id)

        for ch in channels:
            try:
                if update.message.text:
                    await context.bot.send_message(ch, update.message.text)
                elif update.message.photo:
                    await context.bot.send_photo(ch, update.message.photo[-1].file_id, caption=update.message.caption or "")
                elif update.message.video:
                    await context.bot.send_video(ch, update.message.video.file_id, caption=update.message.caption or "")
                elif update.message.document:
                    await context.bot.send_document(ch, update.message.document.file_id, caption=update.message.caption or "")
            except:
                pass

        await update.message.reply_text("📤 تم النشر في قنواتك", reply_markup=user_menu())
        context.user_data["action"] = None

async def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.ALL & (~filters.COMMAND), handle_message))
    print("🚀 البوت شغال...")
    await app.run_polling()

if __name__ == "__main__":
    asyncio.run(main())