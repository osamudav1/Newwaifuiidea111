import asyncio
import math
import random
from datetime import datetime, timedelta
from html import escape
from itertools import groupby

from pyrogram import Client, enums, filters
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)

from YUKIWAFUS import app
from YUKIWAFUS.database.Mangodb import collectiondb, usercardsdb
from YUKIWAFUS.utils.cards import get_card

# ── Rarity Map ────────────────────────────────────────────────────────────────
RARITY_EMOJI = {
    "Common":    "⚪",
    "Uncommon":  "🟢",
    "Rare":      "🔵",
    "Epic":      "🟣",
    "Legendary": "🟡",
    "Mythic":    "🔴",
}

ITEMS_PER_PAGE = 15
AUTO_DELETE = 180  # 3 minutes


# ── DB Helpers ────────────────────────────────────────────────────────────────
def _query(user_id: int, rarity: str | None = None) -> dict:
    return {"user_id": user_id, **({"rarity": rarity} if rarity else {})}


async def has_cards(user_id: int) -> bool:
    return await usercardsdb.find_one({"user_id": user_id}, {"_id": 1}) is not None


async def get_user_filter(user_id: int) -> str | None:
    user = await collectiondb.find_one({"user_id": user_id})
    return user.get("filter_rarity") if user else None


async def set_user_filter(user_id: int, rarity: str | None):
    await collectiondb.update_one(
        {"user_id": user_id},
        {"$set": {"filter_rarity": rarity}},
        upsert=True,
    )


# ── Harem Display ─────────────────────────────────────────────────────────────
async def build_harem_text(
    user_id: int,
    name: str,
    page: int,
    filter_rarity: str | None,
) -> tuple[str, int, int]:
    """Returns (message_text, total_pages, page). Reads only the shown page."""
    query = _query(user_id, filter_rarity)
    distinct = await usercardsdb.count_documents(query)
    total_pages = max(1, math.ceil(distinct / ITEMS_PER_PAGE))
    page = max(0, min(page, total_pages - 1))
    current = await (
        usercardsdb.find(query, {"_id": 0})
        .sort([("rarity", 1), ("name", 1)])
        .skip(page * ITEMS_PER_PAGE)
        .limit(ITEMS_PER_PAGE)
        .to_list(ITEMS_PER_PAGE)
    )

    text = f"<b>🌸 {escape(name)}'s Harem — Page {page + 1}/{total_pages}</b>\n"
    if filter_rarity:
        text += f"<b>Filter: {RARITY_EMOJI.get(filter_rarity, '')} {filter_rarity}</b>\n"
    text += "\n"

    # Group by rarity
    grouped = {}
    for w in current:
        r = w.get("rarity", "Common")
        grouped.setdefault(r, []).append(w)

    for rarity, chars in grouped.items():
        emoji = RARITY_EMOJI.get(rarity, "◈")
        text += f"<b>{emoji} {rarity}</b>\n"
        for w in chars:
            marker = " [🎞️]" if (w.get("video") or w.get("video_id") or w.get("video_url") or w.get("animation")) else ""
            text += f"  ◈ {escape(str(w.get('name', 'Unknown')))}{marker} ×{w.get('count', 1)}\n"
        text += "\n"

    return text, total_pages, page


def build_harem_keyboard(
    page: int,
    total_pages: int,
    user_id: int,
    filter_rarity: str | None,
) -> InlineKeyboardMarkup:
    fr = filter_rarity or "None"
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️", callback_data=f"harem:{page-1}:{user_id}:{fr}"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton("▶️", callback_data=f"harem:{page+1}:{user_id}:{fr}"))

    keyboard = [
        [
            InlineKeyboardButton("🔍 Search", switch_inline_query_current_chat=f"col.{user_id}"),
            InlineKeyboardButton("🎨 Filter", callback_data=f"hmode:{user_id}"),
        ]
    ]
    if nav:
        keyboard.append(nav)

    return InlineKeyboardMarkup(keyboard)


async def get_display_waifu(user_id: int) -> dict | None:
    """Pick fav waifu for display, else random."""
    user = await collectiondb.find_one({"user_id": user_id}, {"favourites": 1})
    if user and user.get("favourites"):
        fav = await get_card(user_id, user["favourites"][0])
        if fav:
            return fav
    distinct = await usercardsdb.count_documents({"user_id": user_id})
    if not distinct:
        return None
    found = await usercardsdb.find({"user_id": user_id}, {"_id": 0}).skip(
        random.randrange(distinct)).limit(1).to_list(1)
    return found[0] if found else None


# ── /harem Command ────────────────────────────────────────────────────────────
@app.on_message(filters.command(["harem", "collection"]))
async def harem_handler(client: Client, message: Message):
    user_id = message.from_user.id

    # Check if viewing someone else's harem
    if message.reply_to_message:
        target = message.reply_to_message.from_user
        user_id = target.id
        name = target.first_name
    else:
        name = message.from_user.first_name

    if not await send_harem(message, user_id, name):
        await message.reply_text(
            f"<b>{escape(name)}</b> has no waifus yet! 😢\nUse /hclaim to get your first one.",
            parse_mode=enums.ParseMode.HTML,
        )


async def send_harem(message: Message, user_id: int, name: str) -> bool:
    """Reply with the user's harem; False when it is empty."""
    if not await has_cards(user_id):
        return False

    filter_rarity = await get_user_filter(user_id)
    text, total_pages, _ = await build_harem_text(user_id, name, 0, filter_rarity)
    keyboard = build_harem_keyboard(0, total_pages, user_id, filter_rarity)
    display = await get_display_waifu(user_id)

    msg = None
    if display and display.get("img_url"):
        try:
            msg = await message.reply_photo(
                photo=display["img_url"],
                caption=text,
                reply_markup=keyboard,
                parse_mode=enums.ParseMode.HTML,
            )
        except Exception:
            pass
    if msg is None:
        msg = await message.reply_text(
            text,
            reply_markup=keyboard,
            parse_mode=enums.ParseMode.HTML,
        )

    asyncio.create_task(_delete_later(msg))
    return True


async def _delete_later(msg):
    await asyncio.sleep(AUTO_DELETE)
    try:
        await msg.delete()
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^my_harem_inline$"))
async def my_harem_button(client: Client, cq: CallbackQuery):
    user = cq.from_user
    if await send_harem(cq.message, user.id, user.first_name):
        await cq.answer()
    else:
        await cq.answer("You have no waifus yet! Use /hclaim first.", show_alert=True)


# ── Harem Pagination Callback ─────────────────────────────────────────────────
@app.on_callback_query(filters.regex(r"^harem:"))
async def harem_callback(client: Client, cq: CallbackQuery):
    _, page, user_id, fr = cq.data.split(":")
    page = int(page)
    user_id = int(user_id)
    filter_rarity = None if fr == "None" else fr

    if cq.from_user.id != user_id:
        return await cq.answer("This is not your harem! 😤", show_alert=True)

    user = await client.get_users(user_id)
    name = user.first_name

    if not await has_cards(user_id):
        return await cq.answer("No waifus found!", show_alert=True)

    text, total_pages, page = await build_harem_text(user_id, name, page, filter_rarity)
    keyboard = build_harem_keyboard(page, total_pages, user_id, filter_rarity)
    display = await get_display_waifu(user_id)

    try:
        if display and display.get("img_url"):
            await cq.message.edit_media(
                media=InputMediaPhoto(display["img_url"], caption=text, parse_mode=enums.ParseMode.HTML),
                reply_markup=keyboard,
            )
        else:
            await cq.message.edit_text(text, reply_markup=keyboard, parse_mode=enums.ParseMode.HTML)
    except Exception:
        pass

    await cq.answer()


async def _edit_body(cq: CallbackQuery, text: str, keyboard: InlineKeyboardMarkup):
    """A photo message has a caption to edit, not text."""
    edit = cq.message.edit_caption if cq.message.photo else cq.message.edit_text
    await edit(text, reply_markup=keyboard, parse_mode=enums.ParseMode.HTML)


# ── /hmode Filter ─────────────────────────────────────────────────────────────
@app.on_message(filters.command("hmode"))
async def hmode_handler(client: Client, message: Message):
    user_id = message.from_user.id
    keyboard = []
    row = []

    for i, (rarity, emoji) in enumerate(RARITY_EMOJI.items(), 1):
        row.append(InlineKeyboardButton(f"{emoji} {rarity}", callback_data=f"set_rarity:{user_id}:{rarity}"))
        if i % 2 == 0:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("🌸 Show All", callback_data=f"set_rarity:{user_id}:None")])

    await message.reply_text(
        "🎨 <b>Select rarity to filter your harem:</b>",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=enums.ParseMode.HTML,
    )


@app.on_callback_query(filters.regex(r"^hmode:"))
async def hmode_callback(client: Client, cq: CallbackQuery):
    user_id = int(cq.data.split(":")[1])
    if cq.from_user.id != user_id:
        return await cq.answer("Not your harem!", show_alert=True)

    keyboard = []
    row = []
    for i, (rarity, emoji) in enumerate(RARITY_EMOJI.items(), 1):
        row.append(InlineKeyboardButton(f"{emoji} {rarity}", callback_data=f"set_rarity:{user_id}:{rarity}"))
        if i % 2 == 0:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🌸 Show All", callback_data=f"set_rarity:{user_id}:None")])

    await _edit_body(cq, "🎨 <b>Select rarity to filter your harem:</b>", InlineKeyboardMarkup(keyboard))
    await cq.answer()


@app.on_callback_query(filters.regex(r"^set_rarity:"))
async def set_rarity_callback(client: Client, cq: CallbackQuery):
    _, user_id, rarity = cq.data.split(":")
    user_id = int(user_id)
    filter_rarity = None if rarity == "None" else rarity

    if cq.from_user.id != user_id:
        return await cq.answer("Not your harem!", show_alert=True)

    await set_user_filter(user_id, filter_rarity)

    label = f"{RARITY_EMOJI.get(filter_rarity, '')} {filter_rarity}" if filter_rarity else "All Rarities"
    # Show the filtered harem in place so the user can page or filter again.
    text, total_pages, _ = await build_harem_text(user_id, cq.from_user.first_name, 0, filter_rarity)
    await _edit_body(cq, text, build_harem_keyboard(0, total_pages, user_id, filter_rarity))
    await cq.answer(f"Filter → {label}", show_alert=False)
