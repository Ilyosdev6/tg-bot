from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler
from bot.keyboards.inline_curator import curator_main_menu_inline, section_choice_inline
from bot.config.config import SUPER_CURATORS, TEST_DATA_PATH, DB_PATH, USER_NOTIFICATION_GROUP_ID
from bot.utils.db import add_helper, is_curator, get_test_by_id, get_tests_by_section, generate_test_csv, get_available_tests
from datetime import datetime, timezone
import os
import csv
import io
from telegram import InputFile  # Missing import for CSV export
import sqlite3
import json
import logging
from datetime import datetime, timezone, timedelta
# Define UTC+5 timezone
UTC_PLUS_5 = timezone(timedelta(hours=5))
# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# Четко определяем состояния
(
    CHOOSING, ADD_HELPER, SELECT_SECTION, ENTER_NAME, UPLOAD_PDF, 
    ENTER_ANSWERS, ASK_TIMER, ENTER_DATE, CONFIRM_SAVE, WAIT_STATS_SECTION,
    HANDLE_STATS_ACTIONS, EXPORT_CSV
) = range(12)
# ВАЖНО: ASK_TIMER должен быть определен отдельно, так как он используется в коде
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from bot.utils.db import get_section_stats, get_top_users, export_section_data





async def handle_csv_export(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    await query.edit_message_text(
        "📤 Export test results from section:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📐 Math", callback_data="csv_section:math")],
            [InlineKeyboardButton("📘 English", callback_data="csv_section:english")],
            [InlineKeyboardButton("🔙 Back to main", callback_data="back_to_main")]
        ])
    )
    return EXPORT_CSV


async def show_section_tests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Обработка кнопки "назад"
    if query.data == "csv_section:back":
        return await handle_csv_export(update, context)
        
    # Получаем название секции из callback_data (формат "csv_section:section_name")
    section = query.data.split(":")[1]
    context.user_data['export_section'] = section
    
    telegram_id = update.effective_user.id
    
    try:
        # Получаем доступные тесты для секции и пользователя
        tests = get_available_tests(section, telegram_id)
        
        if not tests:
            await query.edit_message_text(
                f"❌ No tests found for '{section}' section",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Back", callback_data="csv_section:back")]
                ])
            )
            return EXPORT_CSV
        
        # Создаем клавиатуру с тестами
        keyboard = []
        for test in tests:
            # Формируем текст для кнопки (название теста + дата, если есть)
            button_text = test['name']
            
            # Добавляем дату, если она доступна (пример обработки)
            if 'available_from' in test and test['available_from']:
                try:
                    test_date = test['available_from'].strftime('%d.%m.%Y')
                    button_text += f" ({test_date})"
                except (AttributeError, ValueError):
                    pass
            
            keyboard.append([
                InlineKeyboardButton(
                    button_text, 
                    callback_data=f"csv_test:{test['id']}"
                )
            ])
        
        # Добавляем кнопку "назад" в конец списка
        keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="csv_section:back")])
        
        # Отправляем сообщение со списком тестов
        await query.edit_message_text(
            f"📝 Available tests for '{section}' section:\n\n"
            "Select test to export:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return EXPORT_CSV
        
    except Exception as e:
        logger.error(f"Error in show_section_tests: {e}", exc_info=True)
        await query.edit_message_text(
            f"❌ Error loading tests for '{section}' section. Please try again.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back", callback_data="csv_section:back")]
            ])
        )
        return EXPORT_CSV
async def export_test_results(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "csv_test:back":
        section = context.user_data.get('export_section', 'math')
        # Имитируем callback для возврата к списку тестов
        query.data = f"csv_section:{section}"
        return await show_section_tests(update, context)
    
    try:
        test_id = int(query.data.split(":")[1])
        test = get_test_by_id(test_id)
        
        if not test:
            await query.edit_message_text(
                "❌ Test not found!",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Back", callback_data="csv_test:back")]
                ])
            )
            return EXPORT_CSV
        
        # Показываем индикатор загрузки
        await query.edit_message_text("⏳ Generating CSV file...")
        
        # Генерация CSV
        csv_data = generate_test_csv(test_id)
        
        if not csv_data or csv_data.strip() == "":
            await query.edit_message_text(
                "❌ No data available for this test or error generating CSV.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Back", callback_data="csv_test:back")]
                ])
            )
            return EXPORT_CSV
        
        # Создаем файл в памяти
        csv_file = io.BytesIO()
        csv_file.write(csv_data.encode('utf-8'))
        csv_file.seek(0)
        csv_file.name = f"{test['name']}_results_{datetime.now().strftime('%Y%m%d')}.csv"
        
        # Отправляем файл
        await context.bot.send_document(
            chat_id=query.message.chat_id,
            document=csv_file,
            caption=f"📊 Results for test: {test['name']}"
        )
        
        # Обновляем сообщение с кнопкой "Назад"
        await query.edit_message_text(
            f"✅ Exported results for test: {test['name']}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back to tests", callback_data="csv_test:back")]
            ])
        )
        return EXPORT_CSV
        
    except ValueError as e:
        logger.error(f"Invalid test ID format: {e}")
        await query.edit_message_text(
            "❌ Invalid test ID format",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back", callback_data="csv_test:back")]
            ])
        )
        return EXPORT_CSV
        
    except Exception as e:
        logger.error(f"Error in export_test_results: {e}", exc_info=True)
        await query.edit_message_text(
            "❌ Error exporting test results. Please try again.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back", callback_data="csv_test:back")]
            ])
        )
        return EXPORT_CSV



async def back_to_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    is_super = user.id in SUPER_CURATORS
    
    await query.edit_message_text(
        f"🛠 Hello, Curator {user.first_name}!\nChoose an action:",
        reply_markup=curator_main_menu_inline(is_super=is_super)
    )
    return CHOOSING
async def handle_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Step 1: Section Selection
    await query.edit_message_text(
        "📊 Select section for statistics:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📐 Math", callback_data="stats_section:math")],
            [InlineKeyboardButton("📘 English", callback_data="stats_section:english")],
            [InlineKeyboardButton("🔙 Back", callback_data="back_to_main")]
        ])
    )
    return WAIT_STATS_SECTION


async def show_section_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Исправляем обработку callback_data для кнопки Back
    if query.data == "stats_section:back":
        return await handle_stats(update, context)
        
    section = query.data.split(":")[1]
    
    try:
        stats = get_section_stats(section)
        top_users = get_top_users(section, limit=5)
        
        message = (
            f"📊 <b>{section.capitalize()} Section Statistics:</b>\n\n"
            f"👥 Total users: <b>{stats['total_users']}</b>\n"
            f"📝 Completed tests: <b>{stats['completed_tests']}</b>\n"
            f"🎯 Average accuracy: <b>{stats['avg_accuracy']}%</b>\n\n"
            f"🏆 <b>Top 5 Participants:</b>\n"
        )
        
        for i, user in enumerate(top_users, 1):
            message += (
                f"{i}. {user['name']} - "
                f"Tests: {user['tests_completed']}, "
                f"Score: {user['score']}, "
                f"Accuracy: {user['accuracy']}%\n"
            )
            
        keyboard = [
            [InlineKeyboardButton("📤 Export All Data", callback_data=f"export_section:{section}")],
            [InlineKeyboardButton("🔙 Back to Sections", callback_data="stats_section:back")]
        ]
        
        await query.edit_message_text(
            text=message,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return HANDLE_STATS_ACTIONS
        
    except Exception as e:
        logger.error(f"Error showing stats: {e}")
        await query.edit_message_text("❌ Error loading statistics. Please try again.")
        return ConversationHandler.END


async def export_section_data_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    section = query.data.split(":")[1]
    
    try:
        # Generate CSV file
        csv_data = export_section_data(section)
        csv_file = io.BytesIO(csv_data.encode('utf-8'))
        csv_file.name = f"{section}_stats.csv"
        
        # Send file to user
        await context.bot.send_document(
            chat_id=query.message.chat_id,
            document=csv_file,
            caption=f"📊 Exported data for {section} section"
        )
        
        # Return to stats view by calling show_section_stats with modified callback data
        # Создаем новый query объект для возврата к статистике
        context.user_data['temp_section'] = section
        
        # Обновляем callback_data для правильного возврата
        query.data = f"stats_section:{section}"
        return await show_section_stats(update, context)
        
    except Exception as e:
        logger.error(f"Error exporting data: {e}")
        await query.edit_message_text("❌ Error exporting data. Please try again.")
        return ConversationHandler.END
def has_curator_access(user_id: int) -> bool:
    """Проверяет, имеет ли пользователь доступ к curator панели"""
    if user_id in SUPER_CURATORS:
        return True
    return is_curator(user_id)

async def schedule_test_notification(context: ContextTypes.DEFAULT_TYPE):
    """Отправляет уведомление о тесте в группу"""
    job = context.job
    try:
        logger.info(f"Sending notification for test: {job.data['test_name']}")
        await context.bot.send_message(
            chat_id=USER_NOTIFICATION_GROUP_ID,
            text=(
                f"📢 *New Test Available!*\n\n"
                f"📚 Section: *{job.data['section']}*\n"
                f"🧾 Test: *{job.data['test_name']}*\n\n"
                f"Students can now take this test! 📝"
            ),
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Failed to send notification: {e}", exc_info=True)

async def handle_test_creation_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data

    if action == "confirm_test":
        data = context.user_data

        try:
            # Сохраняем тест в базу данных
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO tests (name, section, file_path, correct_answers, available_from, duration_minutes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                data["new_test_name"],
                data["new_test_section"],
                data["new_test_file"],
                data["new_test_answers"],
                data["new_test_date"],
                data["new_test_timer"]
            ))

            conn.commit()
            conn.close()

            publish_datetime = datetime.fromisoformat(data["new_test_date"])
            if publish_datetime.tzinfo is None:
                publish_datetime = publish_datetime.replace(tzinfo=UTC_PLUS_5)
            
            now = datetime.now(UTC_PLUS_5)
            
            if publish_datetime <= now:
                # Immediate notification
                try:
                    await context.bot.send_message(
                        chat_id=USER_NOTIFICATION_GROUP_ID,
                        text=(
                            f"📢 *New Test Available!*\n\n"
                            f"📚 Section: *{data['new_test_section']}*\n"
                            f"🧾 Test: *{data['new_test_name']}*\n\n"
                            f"Students can now take this test! 📝"
                        ),
                        parse_mode="Markdown"
                    )
                    await query.edit_message_text("✅ Test created and notification sent!")
                except Exception as e:
                    logger.error(f"Failed to send immediate notification: {e}")
                    await query.edit_message_text("✅ Test created but failed to send notification. Please send it manually.")
            else:
                # Schedule notification
                time_until_publish = publish_datetime - now
                context.job_queue.run_once(
                    callback=schedule_test_notification,
                    when=time_until_publish,
                    data={
                        "test_name": data["new_test_name"],
                        "section": data["new_test_section"]
                    },
                    name=f"test_notify_{data['new_test_name']}_{publish_datetime.timestamp()}"
                )
                await query.edit_message_text(
                    f"✅ Test created!\n"
                    f"📅 Notification scheduled for {publish_datetime.strftime('%d.%m.%Y %H:%M')} (UTC+5)"
                )
            
        except Exception as e:
            logger.error(f"Failed to create test: {e}", exc_info=True)
            await query.edit_message_text("❌ Failed to create test. Please try again.")

        context.user_data.clear()
        return ConversationHandler.END

    elif action == "cancel_test":
        await query.edit_message_text("❌ Test creation canceled.")
        context.user_data.clear()
        return ConversationHandler.END

async def curator_panel_inline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if not has_curator_access(user.id):
        await update.message.reply_text("⛔️ You do not have access to the curator panel.")
        return ConversationHandler.END
    
    is_super = user.id in SUPER_CURATORS

    await update.message.reply_text(
        f"🛠 Hello, Curator {user.first_name}!\nChoose an action:",
        reply_markup=curator_main_menu_inline(is_super=is_super)
    )
    return CHOOSING



async def handle_back_to_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle back to main menu navigation"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    user_id = user.id
    is_super = user_id in SUPER_CURATORS
    
    try:
        # Send new message instead of editing
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=f"🛠 Hello, Curator {user.first_name}!\nChoose an action:",
            reply_markup=curator_main_menu_inline(is_super=is_super)
        )
        
        # Optionally delete the previous menu message
        try:
            await context.bot.delete_message(
                chat_id=query.message.chat_id,
                message_id=query.message.message_id
            )
        except Exception as delete_error:
            logger.debug(f"Couldn't delete old message: {delete_error}")
            
    except Exception as e:
        logger.error(f"Error returning to menu: {e}")
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="❌ Couldn't load menu. Please try /curator again."
        )
        return ConversationHandler.END
    
    return CHOOSING

async def curator_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    try:
        data = query.data
        user_id = query.from_user.id
        
        if not has_curator_access(user_id):
            await query.edit_message_text("⛔️ Access denied")
            return ConversationHandler.END

        logger.info(f"Curator callback: {data}")  # Для отладки

        # Обработка основных действий
        if data == "curator:create":
            await query.edit_message_text(
                "📐 Choose section:",
                reply_markup=section_choice_inline()
            )
            context.user_data['last_action'] = 'create_test'
            return SELECT_SECTION

        elif data.startswith("section:"):
            section = data.split(":")[1]
            context.user_data["new_test_section"] = section
            await query.edit_message_text(f"Enter test name for {section}:")
            return ENTER_NAME

        elif data == "curator:stats":
            return await handle_stats(update, context)

        elif data == "curator:csv":
            return await handle_csv_export(update, context)
            
        # Обработка CSV callback'ов
        elif data.startswith("csv_section:"):
            return await show_section_tests(update, context)
            
        elif data.startswith("csv_test:"):
            return await export_test_results(update, context)

        elif data == "curator:add_helper":
            if user_id not in SUPER_CURATORS:
                await query.edit_message_text("⛔️ Admin access required")
                return CHOOSING
            await query.edit_message_text("Enter user ID to add as helper:")
            return ADD_HELPER

        elif data == "curator:back" or data == "back_to_main":
            return await back_to_main_menu(update, context)

        # Обработка статистик
        elif data.startswith("stats_section:"):
            return await show_section_stats(update, context)
            
        elif data.startswith("export_section:"):
            return await export_section_data_handler(update, context)

        else:
            logger.warning(f"Unknown callback data: {data}")
            await query.edit_message_text("⚠️ Unknown command")
            return CHOOSING

    except Exception as e:
        logger.error(f"🔴 CALLBACK ERROR: {e} | Data: {query.data}", exc_info=True)
        await query.edit_message_text("❌ Произошла ошибка. Попробуйте еще раз.")
        return CHOOSING
from bot.utils.db import mark_test_as_missed
from telegram.error import BadRequest
async def user_timeout_job(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    try:
        user_id = job.data["user_id"]
        test_id = job.data["test_id"]
        test_name = job.data.get("test_name", "the test")

        # Mark test as missed in DB
        mark_test_as_missed(user_id, test_id)

        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=(
                    f"⏰ Time's up for *{test_name}*!\n\n"
                    "You didn't submit your answers in time. "
                    "This attempt has been recorded as missed."
                ),
                parse_mode="Markdown"
            )
        except BadRequest as e:
            logger.warning(f"Could not notify user {user_id}: {e}")

        # Clear any ongoing test conversation
        if 'selected_test_id' in context.user_data:
            context.user_data.clear()

    except Exception as e:
        logger.error(f"Error in timeout job: {e}", exc_info=True)
async def receive_test_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    test_name = update.message.text.strip()
    context.user_data["new_test_name"] = test_name

    await update.message.reply_text("📎 Now, please upload the PDF file of the test.")
    return UPLOAD_PDF


async def receive_test_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    document = update.message.document

    if not document or not document.file_name.endswith(".pdf"):
        await update.message.reply_text("❌ Please upload a PDF file.")
        return UPLOAD_PDF

    section = context.user_data["new_test_section"]
    file_path = os.path.join(TEST_DATA_PATH, section)
    os.makedirs(file_path, exist_ok=True)

    full_file_path = os.path.join(file_path, document.file_name)

    try:
        file = await document.get_file()
        await file.download_to_drive(full_file_path)

        context.user_data["new_test_file"] = os.path.join(section, document.file_name)

        await update.message.reply_text("📝 Now enter the correct answers separated by commas (e.g. 1,a,3,b):")
        return ENTER_ANSWERS
    except Exception as e:
        logger.error(f"Failed to download PDF: {e}")
        await update.message.reply_text("❌ Error downloading file. Please try again.")
        return UPLOAD_PDF

# After receive_test_answers, add:
async def receive_test_answers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answers = update.message.text.strip()
    parts = [a.strip() for a in answers.split(",") if a.strip()]

    if not parts:
        await update.message.reply_text("❌ Please enter answers as comma-separated values (e.g. a,b,3,4).")
        return ENTER_ANSWERS

    context.user_data["new_test_answers"] = json.dumps(parts)
    
    logger.info(f"Transitioning from ENTER_ANSWERS to ASK_TIMER (value: {ASK_TIMER})")
    
    await update.message.reply_text(
        "⏱ Enter time limit in *minutes* (0 for no time limit):",
        parse_mode="Markdown"
    )
    return ASK_TIMER
async def receive_test_timer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        minutes = int(update.message.text.strip())
        if minutes < 0:
            raise ValueError
        context.user_data["new_test_timer"] = minutes
        
        await update.message.reply_text(
            "📅 Enter the publish date and time (UTC+5):\n\n"
            "• Format: *DD.MM.YYYY HH:MM* (e.g. 07.08.2025 18:00)\n"
            "• Type *now* for immediate publication",
            parse_mode="Markdown"
        )
        return ENTER_DATE
        
    except ValueError:
        await update.message.reply_text("❌ Please enter a valid number of minutes (e.g. 30).")
        return ASK_TIMER
    

async def receive_publish_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()

    try:
        if text.lower() == "now":
            dt = datetime.now(UTC_PLUS_5)  # Use UTC+5 for current time
            is_immediate = True
        else:
            # Parse as naive datetime first
            naive_dt = datetime.strptime(text, "%d.%m.%Y %H:%M")
            # Convert to UTC+5
            dt = naive_dt.replace(tzinfo=UTC_PLUS_5)
            is_immediate = False

        iso = dt.isoformat()
    except ValueError as e:
        logger.error(f"Invalid date format: {text}, error: {e}")
        await update.message.reply_text(
            "❌ Invalid format. Use *DD.MM.YYYY HH:MM* (e.g. 07.08.2025 18:00) or just type *now*.\n"
            "⏰ Time is interpreted as UTC+5 timezone.",
            parse_mode="Markdown"
        )
        return ENTER_DATE

    context.user_data["new_test_date"] = iso

    data = context.user_data
    # In receive_publish_date():
    summary = (
        f"📋 *Confirm test creation:*\n\n"
        f"📚 Section: *{data['new_test_section']}*\n"
        f"🧾 Name: *{data['new_test_name']}*\n"
        f"⏱ Time limit: *{data.get('new_test_timer', 0)} minutes*\n"
        f"📎 File: `{data['new_test_file']}`\n"
        f"✅ Answers: `{json.loads(data['new_test_answers'])}`\n"
        f"📅 Publish Date: *{dt.strftime('%d.%m.%Y %H:%M')} (UTC+5)*\n\n"
        f"Please confirm:"
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Confirm", callback_data="confirm_test"),
            InlineKeyboardButton("❌ Cancel", callback_data="cancel_test")
        ]
    ])

    await update.message.reply_text(summary, reply_markup=keyboard, parse_mode="Markdown")
    return CONFIRM_SAVE

async def receive_helper_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in SUPER_CURATORS:
        await update.message.reply_text("⛔️ Only Super Curators can add helpers.")
        return ConversationHandler.END

    try:
        telegram_input = update.message.text.strip()
        logger.info(f"Received input for helper ID: {telegram_input}")

        if telegram_input.startswith('/'):
            await update.message.reply_text("❌ Please send only the Telegram ID number.")
            return ADD_HELPER

        helper_id = int(telegram_input)
        logger.info(f"Parsed helper_id: {helper_id}")

        add_helper(helper_id)
        logger.info("add_helper() executed successfully")

        await update.message.reply_text(
            f"✅ User `{helper_id}` has been added as a helper!\n\nUse /curator to return to the curator panel.",
            parse_mode="Markdown"
        )

    except ValueError:
        await update.message.reply_text("❌ Please send a valid Telegram ID (numbers only).")
        return ADD_HELPER
    except Exception as e:
        logger.error(f"Failed to add helper: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Error: {str(e)}")

    return ConversationHandler.END