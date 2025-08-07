# bot/utils/db.py

from datetime import datetime
import json
import csv
import io
import sqlite3
from bot.config.config import DB_PATH
from datetime import datetime
from bot.utils.evaluation import get_rank
import logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
logger = logging.getLogger(__name__)
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # ✅ возвращает dict-подобные строки
    return conn


def register_user(telegram_id, first_name, last_name):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO users (telegram_id, first_name, last_name, registration_date)
            VALUES (?, ?, ?, ?)
        """, (telegram_id, first_name, last_name, datetime.now().isoformat()))
        conn.commit()

def mark_test_as_missed(telegram_id: int, test_id: int):
    """Помечает тест как пропущенный, создавая пустую запись в submissions"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE telegram_id = ?", (telegram_id,))
        row = cursor.fetchone()
        if not row:
            return
        user_id = row[0]

        # Проверяем, есть ли уже запись для этого теста
        cursor.execute("""
            SELECT id FROM submissions WHERE user_id = ? AND test_id = ?
        """, (user_id, test_id))
        
        if cursor.fetchone() is None:
            # Создаем запись о пропущенном тесте с нулевыми результатами
            cursor.execute("""
                INSERT INTO submissions (
                    user_id, test_id, answers, correct_count, accuracy, score, 
                    submitted_at, photo_file_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id, test_id, json.dumps([]), 0, 0.0, 0.0, 
                datetime.now().isoformat(), "MISSED"
            ))
            conn.commit()


def get_correct_answers_for_test(test_id: int):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT correct_answers FROM tests WHERE id = ?", (test_id,))
        row = cursor.fetchone()
        if row and row[0]:  # Проверяем что row[0] не None и не пустая строка
            answers_str = row[0].strip()  # Убираем пробелы
            if not answers_str:  # Если пустая строка после обрезки пробелов
                return []
            
            try:
                # Пытаемся парсить как JSON
                return json.loads(answers_str)
            except (json.JSONDecodeError, TypeError):
                # Если не JSON, пытаемся парсить как строку через запятую
                try:
                    return [a.strip() for a in answers_str.split(',') if a.strip()]
                except:
                    return []
        return []

def get_user_name(telegram_id: int) -> str:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT first_name, last_name FROM users WHERE telegram_id = ?", (telegram_id,))
        row = cursor.fetchone()
        if not row:
            return "Unknown User"
        return f"{row[0]} {row[1]}"


def has_already_submitted(telegram_id: int, test_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT s.id FROM submissions s
            JOIN users u ON u.id = s.user_id
            WHERE u.telegram_id = ? AND s.test_id = ?
        """, (telegram_id, test_id))
        return cursor.fetchone() is not None


def save_submission(user_id, test_id, answers, photo_file_id, correct_count, accuracy, score):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO submissions (user_id, test_id, answers, photo_file_id, correct_count, accuracy, score, submitted_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            test_id,
            json.dumps(answers),
            photo_file_id,
            correct_count,
            accuracy,
            score,
            datetime.now().isoformat()
        ))
        conn.commit()


def get_user_statistics(telegram_id, section):
    with get_connection() as conn:
        cursor = conn.cursor()

        # get user ID and name
        cursor.execute("SELECT id, first_name, last_name FROM users WHERE telegram_id = ?", (telegram_id,))
        user = cursor.fetchone()
        if not user:
            return None
        user_id, first, last = user

        cursor.execute("""
            SELECT t.name, s.accuracy, s.score
            FROM submissions s
            JOIN tests t ON s.test_id = t.id
            WHERE s.user_id = ? AND t.section = ? AND s.photo_file_id != 'MISSED'
        """, (user_id, section))

        rows = cursor.fetchall()

        if not rows:
            return {
                "name": f"{first} {last}",
                "tests": [],
                "total_score": 0.0,
                "avg_accuracy": 0.0,
                "rank": "Novice"
            }

        test_names = []
        total_score = 0
        total_accuracy = 0

        for name, acc, score in rows:
            test_names.append(name)
            total_score += score
            total_accuracy += acc

        avg_accuracy = total_accuracy / len(rows)

        # Calculate rank
        score_total = total_score
        rank = get_rank(score_total)

        return {
            "name": f"{first} {last}",
            "tests": test_names,
            "total_score": score_total,
            "avg_accuracy": avg_accuracy,
            "rank": rank
        }

def is_user_registered(telegram_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE telegram_id = ?", (telegram_id,))
        return cursor.fetchone() is not None


def has_applied_for_helper(user_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM helper_requests WHERE user_id = ?", (user_id,))
        return cursor.fetchone() is not None


def save_helper_request(user_id: int):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO helper_requests (user_id, requested_at)
            VALUES (?, ?)
        """, (user_id, datetime.now().isoformat()))
        conn.commit()

def add_helper(telegram_id: int):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO helpers (telegram_id) VALUES (?)", (telegram_id,))
        conn.commit()

import sqlite3
from bot.config.config import DB_PATH

# Добавьте эти функции в bot/utils/db.py

import sqlite3
from bot.config.config import DB_PATH, SUPER_CURATORS

def is_curator(telegram_id: int) -> bool:
    """Проверяет, является ли пользователь куратором (helper в базе данных)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM helpers WHERE telegram_id = ?", (telegram_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def has_curator_access(telegram_id: int) -> bool:
    """Проверяет, имеет ли пользователь доступ к curator панели (суперкуратор или обычный куратор)"""
    # Суперкураторы имеют доступ всегда
    if telegram_id in SUPER_CURATORS:
        return True
    # Проверяем в базе данных
    return is_curator(telegram_id)

def is_super_curator(telegram_id: int) -> bool:
    """Проверяет, является ли пользователь суперкуратором"""
    return telegram_id in SUPER_CURATORS

def get_available_tests(section, telegram_id=None):
    """Gets available tests for user with debugging"""
    from datetime import datetime
    import json
    import logging

    logger = logging.getLogger(__name__)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        
        # Debug information
        logger.info(f"🔍 Searching tests for section: '{section}', user: {telegram_id}")
        
        # First check all tests in this section
        cursor.execute("""
            SELECT id, name, section, available_from
            FROM tests 
            WHERE LOWER(section) = LOWER(?)
        """, (section,))
        
        all_section_tests = cursor.fetchall()
        logger.info(f"📊 Total tests in section '{section}': {len(all_section_tests)}")
        
        for test in all_section_tests:
            logger.info(f"  - ID: {test[0]}, Name: '{test[1]}', Section: '{test[2]}', Available: {test[3]}")
        
        # Check time-available tests
        cursor.execute("""
            SELECT id, name, available_from
            FROM tests 
            WHERE LOWER(section) = LOWER(?)
              AND available_from <= ?
        """, (section, now))
        
        time_available_tests = cursor.fetchall()
        logger.info(f"⏰ Time-available tests: {len(time_available_tests)}")
        
        if telegram_id:
            # Get user ID
            cursor.execute("SELECT id FROM users WHERE telegram_id = ?", (telegram_id,))
            user_row = cursor.fetchone()
            if not user_row:
                logger.warning(f"❌ User with telegram_id {telegram_id} not found in DB")
                return []
            
            user_id = user_row[0]
            logger.info(f"👤 User ID in DB: {user_id}")
            
            # Check user submissions
            cursor.execute("SELECT test_id FROM submissions WHERE user_id = ?", (user_id,))
            submitted_tests = [row[0] for row in cursor.fetchall()]
            logger.info(f"📝 Already submitted tests: {submitted_tests}")

            # Main query with filtering
            cursor.execute("""
                SELECT t.id, t.name, t.file_path, t.correct_answers, t.duration_minutes
                FROM tests t
                WHERE LOWER(t.section) = LOWER(?)
                  AND t.available_from <= ?
                  AND t.id NOT IN (
                      SELECT test_id FROM submissions WHERE user_id = ?
                  )
                ORDER BY t.available_from DESC
            """, (section, now, user_id))
        else:
            logger.info("👥 Getting all tests without user filtering")
            # Return all tests without user filtering
            cursor.execute("""
                SELECT t.id, t.name, t.file_path, t.correct_answers, t.duration_minutes
                FROM tests t
                WHERE LOWER(t.section) = LOWER(?)
                  AND t.available_from <= ?
                ORDER BY t.available_from DESC
            """, (section, now))

        tests = cursor.fetchall()
        logger.info(f"✅ Found available tests: {len(tests)}")

    test_list = []
    for test_row in tests:
        test_id, name, file_path, correct_answers, duration_minutes = test_row
        
        logger.info(f"  Processing test: ID={test_id}, Name='{name}'")

        parsed_answers = []
        if correct_answers:
            answers_str = correct_answers.strip()
            if answers_str:
                try:
                    parsed_answers = json.loads(answers_str)
                except (json.JSONDecodeError, TypeError):
                    try:
                        parsed_answers = [a.strip() for a in answers_str.split(',') if a.strip()]
                    except:
                        parsed_answers = []

        test_list.append({
            "id": test_id,
            "name": name,
            "file_path": file_path,
            "correct_answers": parsed_answers,
            "duration_minutes": duration_minutes or 0
        })

    return test_list

# Also add function to check DB structure
def debug_database_structure():
    """Debug database structure"""
    import logging
    logger = logging.getLogger(__name__)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        try:
            # Check tests table structure
            cursor.execute("PRAGMA table_info(tests)")
            test_columns = cursor.fetchall()
            
            logger.info("🏗️ Tests table structure:")
            for col in test_columns:
                logger.info(f"  - {col[1]} ({col[2]})")
            
            # Check all sections in DB
            cursor.execute("SELECT DISTINCT section FROM tests")
            sections = cursor.fetchall()
            
            logger.info(f"📚 Sections in DB ({len(sections)}):")
            for section in sections:
                logger.info(f"  - '{section[0]}'")
                
                # Count tests in each section
                cursor.execute("SELECT COUNT(*) FROM tests WHERE section = ?", (section[0],))
                count = cursor.fetchone()[0]
                logger.info(f"    └── Tests: {count}")
            
            # Check users table
            cursor.execute("PRAGMA table_info(users)")
            user_columns = cursor.fetchall()
            
            logger.info("🏗️ Users table structure:")
            for col in user_columns:
                logger.info(f"  - {col[1]} ({col[2]})")
                
        except Exception as e:
            logger.error(f"❌ Error checking DB structure: {e}")

# In your take_test handler change to:
async def take_test_handler_fixed(update, context):
    """Fixed test taking handler"""
    
    user_id = update.effective_user.id
    
    # Get section from callback data
    callback_data = update.callback_query.data
    section = callback_data.split('_')[2]  # take_test_Math -> Math
    
    logger.info(f"👤 User {user_id} selected section: '{section}'")
    
    # Run DB structure debug (only on first run)
    debug_database_structure()
    
    # Use fixed function
    available_tests = get_available_tests(section, user_id)
    
    logger.info(f"📊 Found {len(available_tests)} available tests")
    
    if not available_tests:
        await update.callback_query.edit_message_text(
            f"❌ Sorry, no available tests for section '{section}'.\n"
            f"Possible reasons:\n"
            f"• All tests already completed\n" 
            f"• Tests not yet activated\n"
            f"• Incorrect section name"
        )
        return
    
    # Create keyboard with tests
    keyboard = []
    for test in available_tests:
        keyboard.append([
            InlineKeyboardButton(
                f"📝 {test['name']}", 
                callback_data=f"start_test_{test['id']}"
            )
        ])
    
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_subjects")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.callback_query.edit_message_text(
        f"📚 Available tests for section {section}:\n\n"
        f"Choose a test to take:",
        reply_markup=reply_markup
    )
def get_test_by_id(test_id: int):
    """Получает тест по ID"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, section, file_path, correct_answers, available_from, duration_minutes
            FROM tests WHERE id = ?
        """, (test_id,))
        
        row = cursor.fetchone()
        if row:
            test_id, name, section, file_path, correct_answers, available_from, duration_minutes = row
            
            # Безопасная обработка correct_answers
            parsed_answers = []
            if correct_answers:
                answers_str = correct_answers.strip()
                if answers_str:
                    try:
                        parsed_answers = json.loads(answers_str)
                    except (json.JSONDecodeError, TypeError):
                        try:
                            parsed_answers = [a.strip() for a in answers_str.split(',') if a.strip()]
                        except:
                            parsed_answers = []
            
            return {
                'id': test_id,
                'name': name,
                'section': section,
                'file_path': file_path,
                'correct_answers': parsed_answers,
                'available_from': available_from,
                'duration_minutes': duration_minutes or 0
            }
        return None

def is_test_available(test_id: int) -> bool:
    """Проверяет, доступен ли тест для прохождения"""
    with get_connection() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        
        cursor.execute("""
            SELECT 1 FROM tests 
            WHERE id = ? AND available_from <= ?
        """, (test_id, now))
        
        return cursor.fetchone() is not None

def get_all_tests_debug():
    """Отладочная функция для получения всех тестов"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, section, available_from, duration_minutes FROM tests")
        tests = cursor.fetchall()
        
        test_list = []
        for test in tests:
            test_id, name, section, available_from, duration_minutes = test
            test_list.append({
                'id': test_id,
                'name': name,
                'section': section,
                'available_from': available_from,
                'duration_minutes': duration_minutes
            })
        return test_list

# DEBUG ФУНКЦИЯ - временно для проверки
def debug_check_tests():
    """Отладочная функция для проверки тестов в БД"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name, section, available_from, duration_minutes FROM tests")
        tests = cursor.fetchall()
        
        print("[DEBUG] All tests in database:")
        for test in tests:
            name, section, available_from, duration_minutes = test
            print(f"  - {name} ({section}) - Available from: {available_from}, Duration: {duration_minutes} min")
        
        now = datetime.now().isoformat()
        print(f"[DEBUG] Current time: {now}")
        
        cursor.execute("SELECT name, section FROM tests WHERE available_from <= ?", (now,))
        available_tests = cursor.fetchall()
        
        print(f"[DEBUG] Available tests now:")
        for test in available_tests:
            name, section = test
            print(f"  - {name} ({section})")
def get_section_stats(section):
    """Returns aggregated statistics for a section"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        logger.info(f"Getting stats for section: {section}")
        
        # 1. Get total unique users
        cursor.execute("""
            SELECT COUNT(DISTINCT s.user_id)
            FROM submissions s
            JOIN tests t ON s.test_id = t.id
            WHERE LOWER(t.section) = LOWER(?) 
            AND s.photo_file_id != 'MISSED'
        """, (section,))
        
        total_users = cursor.fetchone()[0] or 0
        logger.info(f"Found {total_users} unique users for section {section}")
        
        # 2. Get completed tests count
        cursor.execute("""
            SELECT COUNT(*)
            FROM submissions s
            JOIN tests t ON s.test_id = t.id
            WHERE LOWER(t.section) = LOWER(?)
            AND s.photo_file_id != 'MISSED'
        """, (section,))
        completed_tests = cursor.fetchone()[0] or 0
        logger.info(f"Found {completed_tests} completed tests for section {section}")
        
        # 3. Get average accuracy
        cursor.execute("""
            SELECT AVG(s.accuracy)
            FROM submissions s
            JOIN tests t ON s.test_id = t.id
            WHERE LOWER(t.section) = LOWER(?)
            AND s.photo_file_id != 'MISSED'
        """, (section,))
        avg_accuracy_result = cursor.fetchone()[0]
        avg_accuracy = round((avg_accuracy_result) if avg_accuracy_result else 0, 2)
        logger.info(f"Calculated average accuracy {avg_accuracy}% for section {section}")
        
        logger.info(f"Stats for {section}: Users={total_users}, Tests={completed_tests}, Accuracy={avg_accuracy}%")
        
        return {
            'total_users': total_users,
            'completed_tests': completed_tests,
            'avg_accuracy': avg_accuracy
        }
    except Exception as e:
        logger.error(f"Database error in get_section_stats: {e}", exc_info=True)
        return {
            'total_users': 0,
            'completed_tests': 0,
            'avg_accuracy': 0.0
        }
    finally:
        conn.close()

def get_top_users(section, limit=5):
    """Returns top users by score in a section"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT u.first_name, u.last_name,
                   COUNT(s.id) as tests_completed,
                   SUM(s.score) as total_score,
                   AVG(s.accuracy) as avg_accuracy
            FROM submissions s
            JOIN tests t ON s.test_id = t.id
            JOIN users u ON s.user_id = u.id
            WHERE LOWER(t.section) = LOWER(?) 
            AND s.photo_file_id != 'MISSED'
            GROUP BY u.id
            ORDER BY total_score DESC, avg_accuracy DESC
            LIMIT ?
        """, (section, limit))
        
        results = []
        for row in cursor.fetchall():
            full_name = f"{row[0] or ''} {row[1] or ''}".strip() or "Unknown"
            results.append({
                'name': full_name,
                'tests_completed': row[2] or 0,
                'score': round(row[3] or 0, 2),
                'accuracy': round((row[4] or 0), 2)
            })
        return results
    except Exception as e:
        logger.error(f"Error getting top users: {e}")
        return []
    finally:
        conn.close()

def export_section_data(section):
    """Generates CSV data for section"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT u.first_name, u.last_name,
                   COUNT(s.id) as tests_completed,
                   SUM(s.score) as total_score,
                   AVG(s.accuracy) as avg_accuracy
            FROM submissions s
            JOIN tests t ON s.test_id = t.id
            JOIN users u ON s.user_id = u.id
            WHERE LOWER(t.section) = LOWER(?) 
            AND s.photo_file_id != 'MISSED'
            GROUP BY u.id
            ORDER BY total_score DESC, avg_accuracy DESC
        """, (section,))
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Name', 'Tests Completed', 'Total Score', 'Average Accuracy (%)'])
        
        for row in cursor.fetchall():
            full_name = f"{row[0] or ''} {row[1] or ''}".strip() or "Unknown"
            writer.writerow([
                full_name,
                row[2] or 0,
                round(row[3] or 0, 2),
                f"{round((row[4] or 0) * 100, 2)}%"
            ])
        
        return output.getvalue()
    except Exception as e:
        logger.error(f"Error exporting section data: {e}")
        return "Name,Tests Completed,Total Score,Average Accuracy (%)\n"
    finally:
        conn.close()

# Дополнительная функция для отладки структуры базы данных
def debug_database_structure():
    """Debug function to check database structure"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Проверим, какие таблицы есть в базе данных
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print("Tables in database:")
        for table in tables:
            print(f"  - {table[0]}")
        
        # Проверим структуру таблиц users и submissions
        for table_name in ['users', 'submissions', 'tests']:
            try:
                cursor.execute(f"PRAGMA table_info({table_name});")
                columns = cursor.fetchall()
                print(f"\nColumns in {table_name}:")
                for column in columns:
                    print(f"  - {column[1]} ({column[2]})")
            except Exception as e:
                print(f"Table {table_name} not found: {e}")
        
        # Проверим количество записей в каждой таблице
        for table_name in ['users', 'submissions', 'tests']:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                count = cursor.fetchone()[0]
                print(f"\nRecords in {table_name}: {count}")
            except Exception as e:
                print(f"Can't count records in {table_name}: {e}")
                
    except Exception as e:
        print(f"Error checking database structure: {e}")
    finally:
        conn.close()

# Функция для проверки данных в таблицах
def debug_check_data(section):
    """Debug function to check actual data in tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Проверим пользователей
        cursor.execute("SELECT id, telegram_id, first_name, last_name FROM users LIMIT 5;")
        users = cursor.fetchall()
        print("Sample users:")
        for user in users:
            print(f"  ID: {user[0]}, Telegram ID: {user[1]}, Name: {user[2]} {user[3]}")
        
        # Проверим тесты
        cursor.execute("SELECT id, name, section FROM tests LIMIT 5;")
        tests = cursor.fetchall()
        print("\nSample tests:")
        for test in tests:
            print(f"  ID: {test[0]}, Name: {test[1]}, Section: {test[2]}")
            
        # Проверим submissions
        cursor.execute("SELECT user_id, test_id, photo_file_id, score, accuracy FROM submissions LIMIT 5;")
        submissions = cursor.fetchall()
        print("\nSample submissions:")
        for submission in submissions:
            print(f"  User ID: {submission[0]}, Test ID: {submission[1]}, Photo: {submission[2]}, Score: {submission[3]}, Accuracy: {submission[4]}")
            
    except Exception as e:
        print(f"Error checking data: {e}")
    finally:
        conn.close()
    """Generates CSV data for section"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT users.full_name,
                   COUNT(test_submissions.id) as tests_completed,
                   SUM(test_submissions.score) as total_score,
                   AVG(test_submissions.accuracy) as avg_accuracy
            FROM test_submissions
            JOIN tests ON test_submissions.test_id = tests.id
            JOIN users ON test_submissions.user_id = users.id
            WHERE tests.section = ? AND test_submissions.status = 'completed'
            GROUP BY users.id
            ORDER BY total_score DESC, avg_accuracy DESC
        """, (section.lower(),))
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Name', 'Tests Completed', 'Total Score', 'Average Accuracy (%)'])
        
        for row in cursor.fetchall():
            writer.writerow([
                row[0] or "Unknown",
                row[1] or 0,
                round(row[2] or 0, 2),
                f"{round((row[3] or 0) * 100, 2)}%"
            ])
        
        return output.getvalue()
    except Exception as e:
        logger.error(f"Error exporting section data: {e}")
        return "Name,Tests Completed,Total Score,Average Accuracy (%)\n"
    finally:
        conn.close()

def get_tests_by_section(section):
    """Returns all tests for a section"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT id, name, available_from 
            FROM tests 
            WHERE section = ? 
            ORDER BY available_from DESC
        """, (section,))
        
        return [{
            'id': row[0],
            'name': row[1],
            'available_from': row[2]
        } for row in cursor.fetchall()]
    finally:
        conn.close()

def to_naive(dt):
    if dt.tzinfo is not None:
        return dt.replace(tzinfo=None)
    return dt

def generate_test_csv(test_id):
    with get_connection() as conn:
        cursor = conn.cursor()

        # Получаем время начала теста (например, available_from или другое поле)
        cursor.execute("SELECT available_from FROM tests WHERE id = ?", (test_id,))
        test_row = cursor.fetchone()
        if not test_row:
            return ""

        test_start_time_str = test_row[0]  # строка с временем начала теста
        test_start_time = datetime.fromisoformat(test_start_time_str)

        # Получаем все сабмиты по этому тесту с нужными полями
        cursor.execute("""
            SELECT u.first_name || ' ' || u.last_name as full_name,
                   s.correct_count,
                   s.score,
                   s.accuracy,
                   s.submitted_at
            FROM submissions s
            JOIN users u ON s.user_id = u.id
            WHERE s.test_id = ?
        """, (test_id,))

        rows = cursor.fetchall()
        if not rows:
            return ""

        # Формируем CSV
        import csv
        import io
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['User', 'Correct Count', 'Score','Accuracy'])

        for row in rows:
            full_name, answers, correct_count, score, submitted_at_str = row

            writer.writerow([full_name, answers, correct_count, score])

        return output.getvalue()
