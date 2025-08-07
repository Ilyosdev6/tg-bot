import sqlite3
from bot.config.config import DB_PATH

def generate_statistics(telegram_id: int, section: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*), SUM(score), AVG(accuracy)
        FROM results
        WHERE telegram_id = ? AND section = ?
    """, (telegram_id, section))
    
    row = cursor.fetchone()
    conn.close()

    if not row or row[0] == 0:
        return {
            "completed": 0,
            "total_score": 0.0,
            "average_accuracy": 0.0,
            "rank": "Novice"
        }

    completed, total_score, avg_accuracy = row
    rank = (
        "Novice" if total_score < 300 else
        "Intermediate" if total_score < 700 else
        "Master"
    )

    return {
        "completed": completed,
        "total_score": round(total_score, 2),
        "average_accuracy": round(avg_accuracy or 0.0, 2),
        "rank": rank
    }
