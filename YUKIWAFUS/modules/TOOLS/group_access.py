from __future__ import annotations

from pyrogram import Client, StopPropagation, filters
from pyrogram.types import Message

import config
from YUKIWAFUS import app
from YUKIWAFUS.database.Mangodb import chatsdb


def _configured_group_ids() -> set[int]:
    return set(config.AUTHORIZED_GROUPS)


async def is_authorized_group(chat_id: int) -> bool:
    if chat_id in _configured_group_ids():
        return True
    if await chatsdb.find_one({"chat_id": chat_id, "game_group_enabled": True}):
        return True
    if _configured_group_ids():
        return False
    return not await chatsdb.find_one({"game_group_enabled": True})


@app.on_message(filters.command("setgamegroup", prefixes=["/", "+"]) & filters.group)
async def set_game_group(client: Client, message: Message):
    if message.from_user.id != config.OWNER_ID:
        raise StopPropagation
    await chatsdb.update_many(
        {"game_group_enabled": True},
        {"$set": {"game_group_enabled": False}},
    )
    await chatsdb.update_one(
        {"chat_id": message.chat.id},
        {"$set": {"chat_id": message.chat.id, "game_group_enabled": True}},
        upsert=True,
    )
    await message.reply_text(
        "✅ ဒီ group ကို bot အသုံးပြုခွင့်ပေးလိုက်ပါပြီ။\n"
        "အခြား group များတွင် bot က အလုပ်လုပ်မည်မဟုတ်ပါ။"
    )
    raise StopPropagation


@app.on_message(filters.command("removegamegroup", prefixes=["/", "+"]) & filters.group)
async def remove_game_group(client: Client, message: Message):
    if message.from_user.id != config.OWNER_ID:
        raise StopPropagation
    await chatsdb.update_one(
        {"chat_id": message.chat.id},
        {"$set": {"game_group_enabled": False}},
        upsert=True,
    )
    await message.reply_text("✅ ဒီ group မှာ bot အသုံးပြုခွင့်ကို ပိတ်လိုက်ပါပြီ။")
    raise StopPropagation


@app.on_message(filters.group, group=-100)
async def block_unauthorized_group_messages(client: Client, message: Message):
    if message.from_user and message.from_user.id == config.OWNER_ID:
        # Owner can configure access from any group.
        if message.text and message.text.split()[0].lstrip("/+").split("@", 1)[0].lower() in {
            "setgamegroup", "removegamegroup"
        }:
            return
    if not await is_authorized_group(message.chat.id):
        raise StopPropagation


@app.on_callback_query(group=-100)
async def block_unauthorized_group_callbacks(client: Client, callback_query):
    message = callback_query.message
    if not message or not message.chat or message.chat.type.value not in {"group", "supergroup"}:
        return
    if not await is_authorized_group(message.chat.id):
        await callback_query.answer("ဒီ group မှာ bot အသုံးပြုခွင့် မရှိသေးပါ။", show_alert=True)
        raise StopPropagation
