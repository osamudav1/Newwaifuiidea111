import re
from html import escape

from pyrogram import Client, enums, filters
from pyrogram.types import Message

from YUKIWAFUS import app
from YUKIWAFUS.database.Mangodb import collectiondb, usercardsdb
from YUKIWAFUS.utils.cards import get_card
from YUKIWAFUS.utils.helpers import sc


async def _find_owned_waifu(user_id: int, value: str):
    needle = value.strip()
    card = await get_card(user_id, needle)
    if card:
        return card
    return await usercardsdb.find_one(
        {"user_id": user_id, "name": {"$regex": f"^{re.escape(needle)}$", "$options": "i"}},
        {"_id": 0},
    )


@app.on_message(filters.command(["fav", "favorite", "favourite"]))
async def favourite_handler(client: Client, message: Message):
    user_id = message.from_user.id
    user = await collectiondb.find_one({"user_id": user_id}) or {}
    favourites = list(user.get("favourites", []))

    if len(message.command) < 2:
        if not favourites:
            return await message.reply_text(
                f"💖 {sc('No favourite waifu set.')}\n"
                f"{sc('Usage')}: <code>/fav &lt;waifu_id or name&gt;</code>",
                parse_mode=enums.ParseMode.HTML,
            )
        return await message.reply_text(
            f"💖 {sc('Favourite waifu')}: <code>{escape(str(favourites[0]))}</code>"
        )

    value = " ".join(message.command[1:])
    waifu = await _find_owned_waifu(user_id, value)
    if not waifu:
        return await message.reply_text(
            f"❌ {sc('That waifu is not in your harem.')}",
        )

    waifu_id = waifu["card"]
    if waifu_id in favourites:
        favourites.remove(waifu_id)
        action = sc("removed from favourites")
    else:
        favourites.insert(0, waifu_id)
        favourites = favourites[:5]
        action = sc("added to favourites")

    await collectiondb.update_one(
        {"user_id": user_id},
        {"$set": {"favourites": favourites}},
        upsert=True,
    )
    await message.reply_text(
        f"💖 <b>{escape(str(waifu.get('name', waifu_id)))}</b> {action}.",
        parse_mode=enums.ParseMode.HTML,
    )
