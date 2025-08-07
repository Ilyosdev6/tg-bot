import sqlite3
from datetime import datetime
from bot.config.config import DB_PATH

def get_available_tests(section: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name FROM tests
        WHERE section = ? AND available_from <= ?
    """, (section, datetime.now().isoformat()))
    
    tests = cursor.fetchall()
    conn.close()

    return [{"id": row[0], "name": row[1]} for row in tests]
