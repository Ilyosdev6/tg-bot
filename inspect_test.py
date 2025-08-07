import sqlite3
from datetime import datetime
from bot.config.config import DB_PATH  # Убедись, что путь корректный

def inspect_tests():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("\n📋 Список всех тестов в базе данных:\n")

    cursor.execute("SELECT id, name, section, available_from FROM tests ORDER BY available_from")
    rows = cursor.fetchall()

    now = datetime.now().isoformat()
    print(f"🕒 Текущее время: {now}\n")

    for row in rows:
        test_id, name, section, available_from = row
        status = "✅ ДОСТУПЕН" if available_from <= now else "⏳ ЖДЁТ"
        print(f"🧾 ID: {test_id} | Название: {name} | Раздел: {section} | "
              f"Дата: {available_from} | Статус: {status}")

    conn.close()

if __name__ == "__main__":
    inspect_tests()
