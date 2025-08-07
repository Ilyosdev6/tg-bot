# bot/keyboards/section_keyboard.py

from telegram import ReplyKeyboardMarkup


def section_choice_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["📐 Math", "📘 English"],
            ["📊 Statistics"]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def section_only_keyboard():
    return ReplyKeyboardMarkup(
        [["📐 Math", "📘 English"]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
