# bot/handlers/user_registration.py

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, MessageHandler, filters
from bot.utils.db import register_user
from bot.keyboards.section_keyboard import section_choice_keyboard

from bot.utils.db import register_user, is_user_registered 
ASK_FIRST_NAME, ASK_LAST_NAME = range(2)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    telegram_id = update.effective_user.id

    if is_user_registered(telegram_id):
        # Пропустить регистрацию
        await update.message.reply_text(
            "👋 You're already registered!\n\nSelect a section below to get started:",
            reply_markup=section_choice_keyboard()
        )
        return ConversationHandler.END

    await update.message.reply_text(
        "👋 *Welcome to the Test Bot!*\n\n"
        "Let’s get you registered.\n\n"
        "👉 Please enter your *first name*:",
        parse_mode="Markdown"
    )
    return ASK_FIRST_NAME

async def ask_last_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["first_name"] = update.message.text
    await update.message.reply_text(
        "✅ Got it!\n\n"
        "📝 Now enter your *last name*:",
        parse_mode="Markdown"
    )
    return ASK_LAST_NAME


async def finish_registration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    first = context.user_data.get("first_name")
    last = update.message.text
    telegram_id = update.effective_user.id

    register_user(telegram_id, first, last)

    await update.message.reply_text(
        f"🎉 *You're registered, {first} {last}!*\n\n"
        "🧪 Please choose a section to begin:",
        reply_markup=section_choice_keyboard(),
        parse_mode="Markdown"
    )
    return ConversationHandler.END
