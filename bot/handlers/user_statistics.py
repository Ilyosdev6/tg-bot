# bot/handlers/user_statistics.py

from telegram import Update
from telegram.ext import ContextTypes
from bot.keyboards.inline_sections import stats_section_keyboard
from bot.utils.db import get_user_statistics
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from bot.config.config import HELPER_APPLICATION_GROUP_ID
from bot.utils.db import save_helper_request, has_applied_for_helper


async def show_section_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"[DEBUG] Statistics button pressed by user: {update.effective_user.id}")
    await update.message.reply_text(
        "📊 Choose a section to view your stats:",
        reply_markup=stats_section_keyboard()
    )


async def handle_stats_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    print(f"[DEBUG] Stats callback data: {data}")

    if data == "stats:back":
        await query.edit_message_text("🔙 Back to main menu.")
        return

    elif data == "apply_helper":
        user = query.from_user

        # Проверяем, не подавал ли уже заявку
        if has_applied_for_helper(user.id):
            await query.edit_message_text("✅ You've already submitted your application.")
            return

        # Получаем stats для отправки в группу
        stats = get_user_statistics(user.id, "Math")  # или глобально, зависит от реализации
        
        # Сохраняем заявку
        save_helper_request(user.id)

        # Отправить в группу
        try:
            await context.bot.send_message(
                chat_id=HELPER_APPLICATION_GROUP_ID,
                text=(
                    f"📥 *New Helper Request*\n\n"
                    f"👤 {user.full_name}\n"
                    f"🆔 ID: `{user.id}`\n\n"
                    f"✅ Completed Tests: {len(stats['tests'])}\n"
                    f"🏅 Total Score: {stats['total_score']:.2f}\n"
                    f"🎯 Average Accuracy: {stats['avg_accuracy']:.2f}%\n"
                    f"🎖 Rank: {stats['rank']}"
                ),
                parse_mode="Markdown"
            )
            await query.edit_message_text("✅ Your request to become a helper has been sent!")
        except Exception as e:
            print(f"[ERROR] Failed to send helper request: {e}")
            await query.edit_message_text("❌ Error sending request. Please try again later.")
        return

    # Обработка выбора секции для статистики
    if data.startswith("stats:"):
        _, section = data.split(":", 1)
        user_id = query.from_user.id

        try:
            stats = get_user_statistics(user_id, section)

            name = stats["name"]
            tests = stats["tests"]
            total_score = stats["total_score"]
            avg_accuracy = stats["avg_accuracy"]
            rank = stats["rank"]

            msg = (
                f"📊 *Your Statistics — {section}*\n\n"
                f"👤 Name: {name}\n"
                f"✅ Completed Tests: {len(tests)}\n"
                f"🏅 Total Score: {total_score:.2f}\n"
                f"🎯 Average Accuracy: {avg_accuracy:.2f}%\n"
                f"🎖 Rank: *{rank}*\n\n"
            )


            # Inline кнопки
            keyboard = [
                [
                    InlineKeyboardButton("📐 Math", callback_data="stats:Math"),
                    InlineKeyboardButton("📘 English", callback_data="stats:English"),
                ],
                [InlineKeyboardButton("🔙 Back", callback_data="stats:back")]
            ]

            # Появляется кнопка "Become a Helper" если выполнены условия
            if rank == "Master" and avg_accuracy >= 85 and not has_applied_for_helper(user_id):
                keyboard.insert(0, [InlineKeyboardButton("🆘 Become a Helper", callback_data="apply_helper")])

            await query.edit_message_text(
                msg,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

        except Exception as e:
            print(f"[ERROR] Failed to get statistics: {e}")
            await query.edit_message_text("❌ Error loading statistics. Please try again later.")