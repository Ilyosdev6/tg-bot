from telegram import ReplyKeyboardMarkup


def curator_main_menu():
    return ReplyKeyboardMarkup(
        [
            ["📥 Create Practical Test"],
            ["📊 View User Statistics"],
            ["📤 Download CSV Results"],
            ["🔙 Back"]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
