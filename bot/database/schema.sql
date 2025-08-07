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

-- Tests table (исправленная версия)
CREATE TABLE IF NOT EXISTS tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    section TEXT NOT NULL,
    total_questions INTEGER,
    correct_answers TEXT,
    timer INTEGER,
    created_by INTEGER,
    available_from TEXT NOT NULL,  -- переименовано из available_from для соответствия коду
    active INTEGER DEFAULT 1,
    duration_minutes INTEGER,
    file_path TEXT,  -- добавлено, так как используется в вашем коде
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- User submissions (исправленная версия)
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

-- Helpers table (исправленная версия)
CREATE TABLE IF NOT EXISTS helpers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    CONSTRAINT unique_helper_telegram_id UNIQUE (telegram_id)
);

-- Helper requests table (исправленная версия)
CREATE TABLE IF NOT EXISTS helper_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE NOT NULL,
    requested_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Создаем индексы для ускорения запросов
CREATE INDEX IF NOT EXISTS idx_submissions_user_id ON submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_submissions_test_id ON submissions(test_id);
CREATE INDEX IF NOT EXISTS idx_tests_section ON tests(section);
CREATE INDEX IF NOT EXISTS idx_users_telegram_id ON users(telegram_id);