# bot/keyboards/inline_sections.py

from telegram import InlineKeyboardMarkup, InlineKeyboardButton


def stats_section_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("📐 Math", callback_data="stats:Math"),
            InlineKeyboardButton("📘 English", callback_data="stats:English"),
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data="stats:back")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)
