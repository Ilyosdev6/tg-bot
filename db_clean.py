from bot.utils.db import get_connection
def clear_db():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users")
        cursor.execute("DELETE FROM tests")
        cursor.execute("DELETE FROM submissions")
        conn.commit()
