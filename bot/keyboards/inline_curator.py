# bot/keyboards/inline_curator.py

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def curator_main_menu_inline(is_super=False):
    buttons = [
        [InlineKeyboardButton("📥 Create Test", callback_data="curator:create")],
        [InlineKeyboardButton("📊 View Stats", callback_data="curator:stats")],
        [InlineKeyboardButton("📤 Export CSV", callback_data="curator:csv")],
    ]
    if is_super:
        buttons.append([InlineKeyboardButton("👥 Add Helper", callback_data="curator:add_helper")])
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data="curator:back")])
    
    return InlineKeyboardMarkup(buttons)

def section_choice_inline():
    keyboard = [
        [
            InlineKeyboardButton("📐 Math", callback_data="section:math"),
            InlineKeyboardButton("📘 English", callback_data="section:english")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)
