

import sqlite3
import os
from pathlib import Path
import logging

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
DB_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "database", "bot_database.db"))

"""
Скрипт для инициализации базы данных с полной поддержкой schema.sql
и дополнительными проверками целостности
"""
import sys


# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('db_setup.log')
    ]
)
logger = logging.getLogger(__name__)

# SQL-схема (встроенная в скрипт как резервный вариант)
BACKUP_SCHEMA = """
-- Users table
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    first_name TEXT,
    last_name TEXT,
    role TEXT DEFAULT 'User',
    registration_date TEXT NOT NULL,
    CONSTRAINT unique_telegram_id UNIQUE (telegram_id)
);

-- Tests table
CREATE TABLE IF NOT EXISTS tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    section TEXT NOT NULL,
    total_questions INTEGER,
    correct_answers TEXT,
    timer INTEGER,
    created_by INTEGER,
    available_from TEXT NOT NULL,
    active INTEGER DEFAULT 1,
    duration_minutes INTEGER,
    file_path TEXT,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- User submissions
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    test_id INTEGER NOT NULL,
    answers TEXT,
    photo_file_id TEXT,
    correct_count INTEGER,
    accuracy REAL,
    score REAL,
    submitted_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (test_id) REFERENCES tests(id),
    CONSTRAINT unique_user_test UNIQUE (user_id, test_id)
);

-- Helpers table
CREATE TABLE IF NOT EXISTS helpers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    CONSTRAINT unique_helper_telegram_id UNIQUE (telegram_id)
);

-- Helper requests table
CREATE TABLE IF NOT EXISTS helper_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE NOT NULL,
    requested_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Индексы
CREATE INDEX IF NOT EXISTS idx_submissions_user_id ON submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_submissions_test_id ON submissions(test_id);
CREATE INDEX IF NOT EXISTS idx_tests_section ON tests(section);
CREATE INDEX IF NOT EXISTS idx_users_telegram_id ON users(telegram_id);
"""

def setup_database():
    """Основная функция инициализации базы данных"""
    conn = None
    try:
        # Создаем директорию для БД
        db_file = Path(DB_PATH)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Инициализация базы данных по пути: {DB_PATH}")
        
        # Подключаемся к БД с включенным foreign_keys
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()
        
        # Проверяем существующие таблицы (исключая системные)
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' 
            AND name NOT LIKE 'sqlite_%'
        """)
        existing_tables = [table[0] for table in cursor.fetchall()]
        
        if existing_tables:
            logger.warning(f"Обнаружены существующие таблицы: {', '.join(existing_tables)}")
            if not confirm_action("Продолжить? Существующие таблицы будут пересозданы (y/n): "):
                logger.info("Отмена операции")
                return
            drop_existing_tables(cursor, existing_tables)
        
        # Создаем таблицы из schema.sql или резервной схемы
        create_tables(cursor)
        
        # Проверяем целостность структуры
        verify_database_structure(cursor)
        
        conn.commit()
        logger.info("База данных успешно инициализирована!")
        
    except Exception as e:
        logger.error(f"Ошибка при инициализации: {e}", exc_info=True)
        raise
    finally:
        if conn:
            conn.close()

def drop_existing_tables(cursor, tables):
    """Безопасное удаление существующих таблиц"""
    if not tables:
        return
        
    logger.info("Удаление существующих таблиц...")
    for table in tables:
        try:
            cursor.execute(f"DROP TABLE IF EXISTS {table}")
            logger.debug(f"Таблица {table} удалена")
        except sqlite3.OperationalError as e:
            logger.warning(f"Не удалось удалить таблицу {table}: {e}")
    logger.info("Удаление таблиц завершено")

def create_tables(cursor):
    """Создание таблиц из schema.sql или резервной схемы"""
    logger.info("Создание таблиц...")
    
    # Пытаемся прочитать schema.sql
    schema_sql = None
    try:
        schema_path = Path(__file__).parent / "schema.sql"
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
        logger.info("Используется schema.sql для создания таблиц")
    except FileNotFoundError:
        logger.warning("Файл schema.sql не найден, используется резервная схема")
        schema_sql = BACKUP_SCHEMA
    
    # Выполняем SQL скрипт
    try:
        cursor.executescript(schema_sql)
    except sqlite3.Error as e:
        logger.error(f"Ошибка выполнения SQL: {e}")
        raise

def verify_database_structure(cursor):
    """Проверка целостности структуры базы данных"""
    logger.info("Проверка структуры базы данных...")
    
    required_tables = {
        'users': ['id', 'telegram_id', 'first_name', 'last_name', 'registration_date'],
        'tests': ['id', 'name', 'section', 'available_from', 'file_path'],
        'submissions': ['id', 'user_id', 'test_id', 'submitted_at'],
        'helpers': ['id', 'telegram_id'],
        'helper_requests': ['id', 'user_id', 'requested_at']
    }
    
    missing_items = []
    
    # Проверяем наличие таблиц и столбцов
    for table, columns in required_tables.items():
        cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
        if not cursor.fetchone():
            missing_items.append(f"Таблица {table}")
            continue
            
        cursor.execute(f"PRAGMA table_info({table})")
        existing_columns = [col[1] for col in cursor.fetchall()]
        for col in columns:
            if col not in existing_columns:
                missing_items.append(f"Столбец {table}.{col}")
    
    # Проверяем индексы
    required_indexes = [
        'idx_submissions_user_id',
        'idx_submissions_test_id',
        'idx_tests_section',
        'idx_users_telegram_id'
    ]
    
    for index in required_indexes:
        cursor.execute(f"SELECT name FROM sqlite_master WHERE type='index' AND name='{index}'")
        if not cursor.fetchone():
            missing_items.append(f"Индекс {index}")
    
    if missing_items:
        logger.error(f"Проблемы в структуре БД:\n- " + "\n- ".join(missing_items))
        raise RuntimeError("Несоответствие структуры базы данных требованиям")
    
    logger.info("Проверка структуры завершена успешно")

def confirm_action(prompt: str) -> bool:
    """Подтверждение действия пользователем"""
    while True:
        answer = input(prompt).strip().lower()
        if answer in ('y', 'yes'):
            return True
        elif answer in ('n', 'no'):
            return False
        print("Пожалуйста, введите 'y' или 'n'")

if __name__ == "__main__":
    print("\n=== Database Setup Script ===")
    print("Этот скрипт инициализирует базу данных с полной проверкой структуры")
    print(f"Файл базы данных: {DB_PATH}\n")
    
    if confirm_action("Продолжить? (y/n): "):
        setup_database()
    else:
        print("Операция отменена")