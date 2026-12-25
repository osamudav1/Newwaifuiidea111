"""/w or .w: reply to a spawned card to get its name and ready-to-copy guess commands."""

from html import escape

from pyrogram import Client, filters
from pyrogram.types import Message

from YUKIWAFUS import app
from YUKIWAFUS.modules.WAIFU.spawn import active_spawns
from YUKIWAFUS.utils.botapi import bot_api


async def _send(message: Message, text: str, keyboard: list | None = None):
    payload = {
        "chat_id": message.chat.id,
        "text": text,
        "parse_mode": "HTML",
        "reply_parameters": {"message_id": message.id},
    }
    if keyboard:
        payload["reply_markup"] = {"inline_keyboard": keyboard}
    await bot_api("sendMessage", payload)


@app.on_message(filters.command("w", prefixes=["/", "."]) & filters.group)
async def w_handler(client: Client, message: Message):
    replied = message.reply_to_message
    if not replied:
        return await _send(message, "ပေါ်လာတဲ့ card ကို reply ထောက်ပြီး <code>/w</code> ရိုက်ပါ။")

    waifu = active_spawns.get(message.chat.id)
    if not waifu or waifu.get("message_id") != replied.id:
        return await _send(message, "ဒီ card က မရှိတော့ပါ (ကောက်ပြီးသား ဒါမှမဟုတ် အချိန်ကုန်သွားပါပြီ)။")

    name = " ".join(str(waifu.get("name") or "Unknown").split())
    hint = f"/guess {name.split()[0]}"
    full = f"/guess {name}"
    await _send(
        message,
        f"<b>Name :</b> {escape(name)}\n"
        f"<b>ID :</b> {escape(str(waifu.get('waifu_id', 'N/A')))}\n"
        f"<b>Rarity :</b> {escape(str(waifu.get('rarity', 'Common')))}\n"
        "________________\n\n"
        f"🔷 <b>Hint :</b> <code>{escape(hint)}</code>\n"
        f"🔶 <b>Full :</b> <code>{escape(full)}</code>",
        [[
            {"text": "📋 Copy Hint", "copy_text": {"text": hint[:256]}},
            {"text": "📋 Copy Full", "copy_text": {"text": full[:256]}},
        ]],
    )
