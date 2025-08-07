# main.py

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)
from bot.config.config import BOT_TOKEN, SUPER_CURATORS
from bot.handlers.user_registration import (
    start, ask_last_name, finish_registration,
    ASK_FIRST_NAME, ASK_LAST_NAME
)
from bot.handlers.take_test import (
    section_selected, test_selected, receive_answers, receive_photo, cancel,
    SELECT_TEST, WAIT_FOR_ANSWERS, WAIT_FOR_PHOTO
)
from bot.handlers.user_statistics import show_section_menu, handle_stats_callback
from bot.handlers.curator_panel import (
    curator_panel_inline, curator_callback_handler,
    receive_helper_id, receive_test_name, receive_test_pdf,
    receive_test_answers, receive_publish_date, back_to_main_menu,
    handle_test_creation_confirmation, receive_test_timer, show_section_stats, 
    export_section_data_handler, handle_stats, show_section_tests, 
    export_test_results, handle_csv_export,
    CHOOSING, ADD_HELPER, SELECT_SECTION, ENTER_NAME, UPLOAD_PDF, 
    ENTER_ANSWERS, ENTER_DATE, CONFIRM_SAVE, ASK_TIMER, HANDLE_STATS_ACTIONS, 
    WAIT_STATS_SECTION, EXPORT_CSV
)

async def debug_tests_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Debug команда для проверки тестов в базе данных"""
    user_id = update.effective_user.id
    if user_id not in SUPER_CURATORS:
        await update.message.reply_text("❌ У вас нет прав для использования этой команды.")
        return
    
    try:
        from bot.utils.db import get_all_tests_debug, get_available_tests
        from datetime import datetime
        
        await update.message.reply_text("🔍 Проверка базы данных...")
        
        all_tests = get_all_tests_debug()
        math_tests = get_available_tests("Math")
        english_tests = get_available_tests("English")
        current_time = datetime.now().isoformat()
        
        debug_info = (
            f"🔍 *Debug Info*\n\n"
            f"⏰ Текущее время: `{current_time}`\n\n"
            f"📊 Всего тестов в БД: {len(all_tests)}\n"
            f"📐 Доступные тесты по математике: {len(math_tests)}\n"
            f"📘 Доступные тесты по английскому: {len(english_tests)}\n\n"
        )
        
        if math_tests:
            debug_info += "📐 *Тесты по математике:*\n"
            for test in math_tests:
                debug_info += f"• {test['name']}\n"
            debug_info += "\n"
        
        if english_tests:
            debug_info += "📘 *Тесты по английскому:*\n"
            for test in english_tests:
                debug_info += f"• {test['name']}\n"
        
        await update.message.reply_text(debug_info, parse_mode="Markdown")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при получении данных: {str(e)}")


def main():
    """Главная функция запуска бота"""
    try:
        app = ApplicationBuilder().token(BOT_TOKEN).build()
        
        # Регистрация пользователя
        registration_conv = ConversationHandler(
            entry_points=[CommandHandler("start", start)],
            states={
                ASK_FIRST_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_last_name)],
                ASK_LAST_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, finish_registration)],
            },
            fallbacks=[CommandHandler("start", start)],
            name="registration_conversation",
            persistent=False,
        )

        # Прохождение теста
        test_conv_handler = ConversationHandler(
            entry_points=[
                MessageHandler(filters.Regex(r'^(📐 Math|📘 English)$'), section_selected)
            ],
            states={
                SELECT_TEST: [
                    CallbackQueryHandler(test_selected, pattern=r'^test_\d+$'),
                    CallbackQueryHandler(test_selected, pattern='^back_to_sections$')
                ],
                WAIT_FOR_ANSWERS: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, receive_answers),
                ],
                WAIT_FOR_PHOTO: [
                    MessageHandler(filters.PHOTO, receive_photo),
                ],
            },
            fallbacks=[
                CommandHandler('cancel', cancel),
                CallbackQueryHandler(cancel, pattern='^cancel$'),
                MessageHandler(filters.COMMAND, cancel)
            ],
            allow_reentry=True,
            name="test_conversation",
            persistent=False,
        )

        # Панель куратора - ПОЛНОСТЬЮ ИСПРАВЛЕННАЯ ВЕРСИЯ
        curator_conv = ConversationHandler(
            entry_points=[
                CommandHandler("curator", curator_panel_inline)
            ],
            states={
                CHOOSING: [
                    # Основные команды куратора
                    CallbackQueryHandler(curator_callback_handler),
                ],
                SELECT_SECTION: [
                    # Выбор секции при создании теста - ловим ВСЕ callback'ы
                    CallbackQueryHandler(curator_callback_handler),
                ],
                ADD_HELPER: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, receive_helper_id)
                ],
                ENTER_NAME: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, receive_test_name)
                ],
                UPLOAD_PDF: [
                    MessageHandler(filters.Document.PDF, receive_test_pdf)
                ],
                ENTER_ANSWERS: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, receive_test_answers)
                ],
                ASK_TIMER: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, receive_test_timer)
                ],
                ENTER_DATE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, receive_publish_date)
                ],
                CONFIRM_SAVE: [
                    CallbackQueryHandler(handle_test_creation_confirmation, pattern="^confirm_test$"),
                    CallbackQueryHandler(handle_test_creation_confirmation, pattern="^cancel_test$")
                ],
                WAIT_STATS_SECTION: [
                    CallbackQueryHandler(curator_callback_handler),
                ],
                HANDLE_STATS_ACTIONS: [
                    CallbackQueryHandler(curator_callback_handler),
                ],
                EXPORT_CSV: [
                    CallbackQueryHandler(curator_callback_handler),
                ],
            },
            fallbacks=[
                CommandHandler("curator", curator_panel_inline),
                CallbackQueryHandler(back_to_main_menu, pattern="^curator:back$")
            ],
            name="curator_conversation",
            persistent=False,
        )

        # Добавляем обработчики в правильном порядке приоритета
        app.add_handler(registration_conv)
        
        # Обработка кнопки статистики (высокий приоритет)
        app.add_handler(MessageHandler(filters.Regex("^📊 Statistics$"), show_section_menu))
        app.add_handler(CallbackQueryHandler(handle_stats_callback, pattern="^stats:"))
        app.add_handler(CallbackQueryHandler(handle_stats_callback, pattern="^apply_helper$"))
        
        # Остальные конверсации
        app.add_handler(test_conv_handler)
        app.add_handler(curator_conv)
        
        # Debug команды
        app.add_handler(CommandHandler("debug_tests", debug_tests_command))
        
        print("✅ Бот запущен и готов к работе...")
        print(f"📱 Bot token: {BOT_TOKEN[:10]}...")
        print(f"👑 Super curators: {len(SUPER_CURATORS)}")
        
        # Получаем job_queue для использования в таймерах
        job_queue = app.job_queue
        
        # Запуск бота
        app.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True
        )
        
    except Exception as e:
        print(f"❌ Ошибка при запуске бота: {e}")
        raise


if __name__ == "__main__":
    main()