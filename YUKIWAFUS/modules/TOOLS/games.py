from __future__ import annotations

import random
from html import escape

from pyrogram import Client, enums, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from YUKIWAFUS import app

GAME_BUTTONS = [
    ("🔴⚫ Roulette", "game:roulette"),
    ("🎰 Slots", "game:slots"),
    ("🎲 Dice", "game:dice"),
    ("📦 Shell Game", "game:shell"),
    ("🏀 Basketball", "game:basketball"),
    ("🎯 Darts", "game:darts"),
    ("🎳 Bowling", "game:bowling"),
    ("⚽ Football", "game:football"),
]


def games_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(GAME_BUTTONS[0][0], callback_data=GAME_BUTTONS[0][1]),
         InlineKeyboardButton(GAME_BUTTONS[1][0], callback_data=GAME_BUTTONS[1][1]),
         InlineKeyboardButton(GAME_BUTTONS[2][0], callback_data=GAME_BUTTONS[2][1])],
        [InlineKeyboardButton(GAME_BUTTONS[3][0], callback_data=GAME_BUTTONS[3][1]),
         InlineKeyboardButton(GAME_BUTTONS[4][0], callback_data=GAME_BUTTONS[4][1]),
         InlineKeyboardButton(GAME_BUTTONS[5][0], callback_data=GAME_BUTTONS[5][1])],
        [InlineKeyboardButton(GAME_BUTTONS[6][0], callback_data=GAME_BUTTONS[6][1]),
         InlineKeyboardButton(GAME_BUTTONS[7][0], callback_data=GAME_BUTTONS[7][1])],
    ])


@app.on_callback_query(filters.regex(r"^games_menu$"))
async def games_menu_callback(client: Client, callback_query):
    await callback_query.answer()
    await callback_query.message.reply_text(
        "🎮 <b>ဂိမ်းများ</b>\n\nအောက်ပါဂိမ်းတစ်ခုကို ရွေးပြီး နှိပ်ကစားနိုင်ပါသည်။",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=games_keyboard(),
    )


@app.on_message(filters.command("games", prefixes=["/", "+"]))
async def games_command(client: Client, message: Message):
    await message.reply_text(
        "🎮 <b>ဂိမ်းများ</b>\n\nအောက်ပါဂိမ်းတစ်ခုကို ရွေးပြီး နှိပ်ကစားနိုင်ပါသည်။",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=games_keyboard(),
    )


@app.on_callback_query(filters.regex(r"^game:(roulette|slots|dice|shell|basketball|darts|bowling|football)$"))
async def game_callback(client: Client, callback_query):
    game = callback_query.data.split(":", 1)[1]
    labels = {
        "roulette": "Roulette",
        "slots": "Slots",
        "dice": "Dice",
        "shell": "Shell Game",
        "basketball": "Basketball",
        "darts": "Darts",
        "bowling": "Bowling",
        "football": "Football",
    }
    await callback_query.answer(f"{labels[game]} စတင်ပါပြီ။")
    chat_id = callback_query.message.chat.id
    user = callback_query.from_user

    if game in {"dice", "roulette", "shell"}:
        result = random.randint(1, 6)
        names = {"dice": "Dice", "roulette": "Roulette", "shell": "Shell Game"}
        await client.send_message(
            chat_id,
            f"🎮 <b>{names[game]}</b>\n👤 {escape(user.first_name)}\n\n"
            f"ရလဒ်: <b>{result}</b>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=games_keyboard(),
        )
        return

    emoji = {
        "slots": "🎰",
        "basketball": "🏀",
        "darts": "🎯",
        "bowling": "🎳",
        "football": "⚽",
    }[game]
    await client.send_dice(chat_id, emoji=emoji, reply_markup=games_keyboard())
