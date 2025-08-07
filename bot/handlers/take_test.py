from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler
from bot.utils.db import (
    get_available_tests, save_submission, get_correct_answers_for_test,
    is_user_registered, debug_check_tests, get_test_by_id,
    is_test_available, get_connection, get_user_name, mark_test_as_missed
)
from bot.utils.evaluation import evaluate_answers
from bot.config.config import TEST_DATA_PATH, FAIRNESS_CHECK_GROUP_ID
import os
from telegram.error import BadRequest
import logging
import time
from datetime import datetime


# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
SELECT_TEST, WAIT_FOR_ANSWERS, WAIT_FOR_PHOTO = range(3)

async def section_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle section selection"""
    user = update.effective_user

    if not is_user_registered(user.id):
        await update.effective_message.reply_text("⚠️ Please register first using /start command.")
        return ConversationHandler.END

    # Determine section from button
    text = update.message.text if update.message else update.callback_query.message.text

    if "📐" in text:
        section = "Math"
    elif "📘" in text:
        section = "English"
    else:
        await update.effective_message.reply_text("❌ Invalid selection.")
        return ConversationHandler.END

    context.user_data["selected_section"] = section
    return await send_test_list(update, context, section)

async def send_test_list(update: Update, context: ContextTypes.DEFAULT_TYPE, section: str):
    """Show list of available tests with only section back button"""
    user_id = update.effective_user.id
    debug_check_tests()

    available_tests = get_available_tests(section, user_id)
    logger.info(f"Found {len(available_tests)} available tests for {section}")

    if not available_tests:
        await update.effective_message.reply_text(f"⚠️ No available tests in {section} section yet.")
        return ConversationHandler.END

    keyboard = [
        [InlineKeyboardButton(f"📝 {test['name']}", callback_data=f"test_{test['id']}")]
        for test in available_tests
    ]
    
    # Only back to sections button
    keyboard.append([InlineKeyboardButton("🔙 Back to Sections", callback_data="back_to_sections")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.effective_message.reply_text(
        f"📚 Available tests in *{section}*:\n\nSelect a test to start:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

    return SELECT_TEST

def is_test_deadline_passed(context: ContextTypes.DEFAULT_TYPE, user_id: int, test_id: int):
    """Check if test deadline has passed for user"""
    key = f"test_start_{user_id}_{test_id}"
    if key not in context.user_data:
        return False
    
    test_info = context.user_data.get("test_info")
    if not test_info:
        return False
    
    duration_minutes = test_info.get("duration_minutes", 0)
    if duration_minutes <= 0:
        return False
    
    start_time = context.user_data[key]
    elapsed_minutes = (time.time() - start_time) / 60
    
    return elapsed_minutes > duration_minutes

from datetime import datetime

async def test_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    try:
        test_id = int(query.data.split("_")[1])
        test = get_test_by_id(test_id)

        if not test:
            await query.edit_message_text("❌ Test not found.")
            return ConversationHandler.END

        if not is_test_available(test_id):
            await query.edit_message_text("⚠️ This test is not available yet.")
            return ConversationHandler.END

        # Сохраняем время начала теста в формате ISO-строки
        context.user_data['test_start_time'] = datetime.utcnow().isoformat()
        context.user_data['selected_test_id'] = test_id
        context.user_data['test_info'] = test

        pdf_path = os.path.join(TEST_DATA_PATH, test['file_path'])

        with open(pdf_path, 'rb') as pdf_file:
            await query.edit_message_text("📄 Loading test document...")
            await query.message.reply_document(
                document=pdf_file,
                filename=f"{test['name']}.pdf",
                caption=(
                    f"📝 *{test['name']}*\n\n"
                    "Please review the test and submit your answers.\n"
                    "Format: comma-separated values (e.g., a,b,1,c)\n\n"
                    "*Send your answers as text:*"
                ),
                parse_mode="Markdown"
            )

        duration = test.get("duration_minutes", 0)
        if duration > 0:
            user_id = query.from_user.id
            current_jobs = context.job_queue.get_jobs_by_name(f"timeout_{user_id}_{test_id}")
            for job in current_jobs:
                job.schedule_removal()

            context.job_queue.run_once(
                user_timeout_job,
                when=duration * 60,
                data={
                    "user_id": user_id,
                    "test_id": test_id,
                    "test_name": test["name"],
                    "chat_id": query.message.chat_id
                },
                name=f"timeout_{user_id}_{test_id}"
            )
            await query.message.reply_text(
                f"⏳ You have {duration} minutes to complete this test!\n"
                "The timer started when you selected this test."
            )

        return WAIT_FOR_ANSWERS

    except FileNotFoundError:
        await query.edit_message_text("❌ Test file not found. Please contact administrator.")
        return ConversationHandler.END
    except Exception as e:
        logger.error(f"Error in test selection: {e}", exc_info=True)
        await query.edit_message_text("❌ Error loading test. Please try again.")
        return ConversationHandler.END

async def user_timeout_job(context: ContextTypes.DEFAULT_TYPE):
    """Handle test timeout"""
    job = context.job
    try:
        user_id = job.data["user_id"]
        test_id = job.data["test_id"]
        test_name = job.data.get("test_name", "the test")
        chat_id = job.data["chat_id"]

        # Mark as missed in database
        mark_test_as_missed(user_id, test_id)

        # Mark test as expired in context
        context.user_data[f"test_expired_{user_id}_{test_id}"] = True

        try:
            await context.bot.send_message(
                chat_id=chat_id,
                text=(
                    f"⏰ Time's up for *{test_name}*!\n\n"
                    "You didn't submit your answers in time. "
                    "This attempt has been recorded as missed.\n"
                    "❌ You can no longer submit answers for this test."
                ),
                parse_mode="Markdown"
            )
        except BadRequest as e:
            logger.warning(f"Could not notify user {user_id}: {e}")

    except Exception as e:
        logger.error(f"Error in timeout job: {e}", exc_info=True)

async def receive_answers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle answer submission"""
    user_id = update.effective_user.id
    test_id = context.user_data.get("selected_test_id")
    
    # Check if test deadline has passed
    if is_test_deadline_passed(context, user_id, test_id) or context.user_data.get(f"test_expired_{user_id}_{test_id}", False):
        await update.message.reply_text(
            "⏰ Sorry, the time limit for this test has expired.\n"
            "❌ You can no longer submit answers for this test."
        )
        context.user_data.clear()
        return ConversationHandler.END
    
    user_answers = update.message.text.strip()
    answers_list = [a.strip() for a in user_answers.split(",") if a.strip()]

    if not answers_list:
        await update.message.reply_text("❌ Please provide valid answers separated by commas.")
        return WAIT_FOR_ANSWERS

    context.user_data["user_answers"] = answers_list

    await update.message.reply_text(
        f"✅ Answers received: `{', '.join(answers_list)}`\n\n"
        f"📸 Now please send a photo of your work (solutions, calculations, etc.)",
        parse_mode="Markdown"
    )

    return WAIT_FOR_PHOTO

async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle photo submission and evaluation"""
    user_id = update.effective_user.id
    test_id = context.user_data.get("selected_test_id")
    
    # Check if test deadline has passed
    if is_test_deadline_passed(context, user_id, test_id) or context.user_data.get(f"test_expired_{user_id}_{test_id}", False):
        await update.message.reply_text(
            "⏰ Sorry, the time limit for this test has expired.\n"
            "❌ You can no longer submit answers for this test."
        )
        context.user_data.clear()
        return ConversationHandler.END
    
    if not update.message.photo:
        await update.message.reply_text("📸 Please send a photo.")
        return WAIT_FOR_PHOTO

    try:
        user = update.effective_user
        photo = update.message.photo[-1]
        user_answers = context.user_data["user_answers"]
        test_info = context.user_data["test_info"]

        # Evaluate answers
        correct_answers = get_correct_answers_for_test(test_id)
        evaluation = evaluate_answers(user_answers, correct_answers)

        # Save submission
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM users WHERE telegram_id = ?", (user.id,))
            user_db_id = cursor.fetchone()[0]

            save_submission(
                user_id=user_db_id,
                test_id=test_id,
                answers=user_answers,
                photo_file_id=photo.file_id,
                correct_count=evaluation["correct_count"],
                accuracy=evaluation["accuracy"],
                score=evaluation["score"],
            )

        # Send to fairness check group
        full_name = get_user_name(user.id)
        await context.bot.send_photo(
            chat_id=FAIRNESS_CHECK_GROUP_ID,
            photo=photo.file_id,
            caption=(
                f"🕵️ Submission from {full_name}\n"
                f"📚 Test: {test_info['name']}\n"
                f"✅ Correct: {evaluation['correct_count']}/{len(correct_answers)}\n"
                f"📊 Accuracy: {evaluation['accuracy']:.1f}%\n"
                f"🏅 Score: {evaluation['score']:.2f}"
            )
        )

        # Show results to user
        review = [
            f"{i}. `{ua}` {'✅' if ua.lower() == ca.lower() else f'❌ (correct: `{ca}`)'}"
            for i, (ua, ca) in enumerate(evaluation["comparison"], start=1)
        ]

        await update.message.reply_text(
            f"🎯 *Test Results*\n\n"
            f"📚 Test: *{test_info['name']}*\n"
            f"✅ Correct: {evaluation['correct_count']}/{len(correct_answers)}\n"
            f"📊 Accuracy: {evaluation['accuracy']:.1f}%\n"
            f"🏅 Score: {evaluation['score']:.2f}\n\n"
            f"📋 *Answer Review:*\n" + "\n".join(review),
            parse_mode="Markdown"
        )

        # Cancel any remaining timer
        current_jobs = context.job_queue.get_jobs_by_name(f"timeout_{user.id}_{test_id}")
        for job in current_jobs:
            job.schedule_removal()

    except Exception as e:
        logger.error(f"Error processing submission: {e}", exc_info=True)
        await update.message.reply_text("❌ Error saving your submission.")
    
    # Clean up context data
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel the current operation and clean up timer"""
    user_id = update.effective_user.id
    if 'selected_test_id' in context.user_data:
        test_id = context.user_data["selected_test_id"]
        # Remove any pending timeout jobs
        current_jobs = context.job_queue.get_jobs_by_name(f"timeout_{user_id}_{test_id}")
        for job in current_jobs:
            job.schedule_removal()
    
    await update.message.reply_text("❌ Operation cancelled.")
    context.user_data.clear()
    return ConversationHandler.END