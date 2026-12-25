"""Owner tools: /cinfo (one user's data) and /api all delete (wipe every card)."""

import io
import json
import secrets
import time
from collections import Counter
from datetime import datetime
from html import escape

from pyrogram import Client, enums, filters
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import config
from YUKIWAFUS import app
from YUKIWAFUS.database.Mangodb import (
    backupdb, balancedb, collectiondb, favdb, game_statsdb, gbansdb,
    giftdb, haremdb, titlesdb, tradedb, usercardsdb, usersdb, waifudb,
)
from YUKIWAFUS.Logging import LOGGER
from YUKIWAFUS.utils.cards import clear_cards, get_cards

CONFIRM_TTL = 120
RARITY_EMOJI = {
    "Common": "⚪", "Uncommon": "🟢", "Rare": "🔵", "Epic": "🟣",
    "Legendary": "🟡", "Mythic": "🔴", "Supreme": "🪞",
}

# One-time tokens, so an old "yes" button cannot delete anything later.
_confirmations: dict[str, tuple[str, int, float]] = {}


def _new_token(action: str, target: int) -> str:
    token = secrets.token_hex(6)
    _confirmations[token] = (action, target, time.monotonic() + CONFIRM_TTL)
    return token


def _take_token(token: str, action: str) -> int | None:
    entry = _confirmations.pop(token, None)
    if not entry or entry[0] != action or time.monotonic() > entry[2]:
        return None
    return entry[1]


def _confirm_keyboard(prefix: str, token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ သေချာတယ်၊ ဖျက်မယ်", callback_data=f"{prefix}:yes:{token}"),
        InlineKeyboardButton("❌ မဖျက်တော့ဘူး", callback_data=f"{prefix}:no:{token}"),
    ]])


async def _owner_only(cq: CallbackQuery) -> bool:
    if cq.from_user.id == config.OWNER_ID:
        return True
    await cq.answer("Owner ပဲ နှိပ်လို့ရပါတယ်။", show_alert=True)
    return False


# ── /cinfo ────────────────────────────────────────────────────────────────────
async def build_user_info(user) -> str:
    uid = user.id
    doc = await collectiondb.find_one({"user_id": uid}) or {}
    cards = await get_cards(uid)
    balance = await balancedb.find_one({"user_id": uid}) or {}
    stats = await game_statsdb.find({"user_id": uid}).to_list(None)
    total = lambda key: sum(int(d.get(key, 0) or 0) for d in stats)

    role = ("👑 Owner" if uid == config.OWNER_ID
            else "🛡 Sudo" if uid in config.SUDO_USERS else "👤 User")
    banned = await gbansdb.find_one({"user_id": uid})
    registered = await usersdb.find_one({"user_id": uid})

    title = None
    if doc.get("equipped_title"):
        title = await titlesdb.find_one({"type": "catalog", "title_id": doc["equipped_title"]})

    names = {c["card"]: str(c.get("name", "Unknown")) for c in cards}
    total_cards = sum(c.get("count", 1) for c in cards)
    rarities = Counter()
    for c in cards:
        rarities[str(c.get("rarity", "Common"))] += c.get("count", 1)
    rarity_lines = "\n".join(
        f"{RARITY_EMOJI.get(name, '◈')} {escape(name)} : <b>{count}</b>"
        for name, count in rarities.most_common()
    ) or "—"
    favourites = "\n".join(
        f"• <code>{escape(str(f))}</code> {escape(names.get(str(f), ''))}"
        for f in doc.get("favourites", [])
    ) or "—"
    newest = sorted(cards, key=lambda c: c.get("got_at") or 0, reverse=True)[:10]
    recent = "\n".join(
        f"• <code>{escape(c['card'])}</code> {escape(names[c['card']])} ×{c.get('count', 1)}"
        for c in newest
    ) or "—"
    last_claim = doc.get("last_claim")

    return (
        f"<b>📋 User Information</b>\n\n"
        f"<blockquote>"
        f"👤 အမည် : <a href='tg://user?id={uid}'>{escape(user.first_name or str(uid))}</a>\n"
        f"🔖 Username : {'@' + escape(user.username) if user.username else '—'}\n"
        f"🆔 ID : <code>{uid}</code>\n"
        f"🎖 အဆင့် : {role}\n"
        f"📝 Bot မှာ စာရင်းသွင်းပြီး : {'ဟုတ်' if registered else 'မဟုတ်'}\n"
        f"🚫 Global ban : {'ခံထားရ' if banned else 'မရှိ'}"
        f"</blockquote>\n"
        f"<blockquote>"
        f"💵 Balance : <b>{int(balance.get('coins', 0)):,}</b>\n"
        f"🏷 Title : {escape(title['name']) if title else '—'} "
        f"(ပိုင်ထား {len(doc.get('owned_titles', []))})\n"
        f"🎁 နောက်ဆုံး claim : "
        f"{last_claim.strftime('%d/%m/%Y %H:%M UTC') if isinstance(last_claim, datetime) else '—'}"
        f"</blockquote>\n"
        f"<blockquote>"
        f"🎯 Guess : <b>{total('total_guesses')}</b>\n"
        f"⚔️ Battle : <b>{total('battles')}</b> "
        f"(နိုင် {total('wins')} / ရှုံး {total('losses')})\n"
        f"✨ XP : <b>{total('xp'):,}</b>"
        f"</blockquote>\n"
        f"<b>🎴 Harem : {total_cards} ကတ် (မတူတာ {len(cards)})</b>\n"
        f"<blockquote>{rarity_lines}</blockquote>\n"
        f"<b>💖 Favourites</b>\n<blockquote>{favourites}</blockquote>\n"
        f"<b>🆕 နောက်ဆုံးရ ၁၀ ကတ်</b>\n<blockquote>{recent}</blockquote>"
    )


def _info_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🗑 Delete Harem", callback_data=f"cdel:ask:{user_id}")
    ]])


@app.on_message(filters.command("cinfo") & filters.user(config.OWNER_ID))
async def cinfo_cmd(client: Client, message: Message):
    replied = message.reply_to_message
    target = replied.from_user if replied else None
    if not target or target.is_bot:
        return await message.reply_text(
            "⚠️ ကြည့်ချင်တဲ့သူရဲ့ message ကို reply ထောက်ပြီး <code>/cinfo</code> ရိုက်ပါ။",
            parse_mode=enums.ParseMode.HTML,
        )
    await message.reply_text(
        await build_user_info(target),
        parse_mode=enums.ParseMode.HTML,
        reply_markup=_info_keyboard(target.id),
    )


@app.on_callback_query(filters.regex(r"^cdel:ask:\d+$"))
async def harem_delete_ask(client: Client, cq: CallbackQuery):
    if not await _owner_only(cq):
        return
    user_id = int(cq.data.rsplit(":", 1)[1])
    await cq.answer()
    await cq.message.reply_text(
        f"⚠️ <code>{user_id}</code> ရဲ့ harem ကတ်အားလုံး ဖျက်မှာ သေချာပါသလား? "
        "ပြန်ယူလို့ မရပါ။",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=_confirm_keyboard("cdel", _new_token("harem", user_id)),
    )


@app.on_callback_query(filters.regex(r"^cdel:(yes|no):[a-f0-9]+$"))
async def harem_delete_confirm(client: Client, cq: CallbackQuery):
    if not await _owner_only(cq):
        return
    _, choice, token = cq.data.split(":")
    user_id = _take_token(token, "harem")
    if choice == "no":
        await cq.answer()
        return await cq.message.edit_text("❌ မဖျက်တော့ပါ။")
    if user_id is None:
        await cq.answer()
        return await cq.message.edit_text("⌛ အချိန်ကုန်ပါပြီ။ /cinfo ပြန်ရိုက်ပါ။")

    await clear_cards(user_id)
    await haremdb.delete_many({"user_id": user_id})
    await favdb.delete_many({"user_id": user_id})
    await cq.answer("Harem ဖျက်ပြီးပါပြီ။")
    await cq.message.edit_text(
        f"🗑 <code>{user_id}</code> ရဲ့ harem ကို ဖျက်ပြီးပါပြီ။", parse_mode=enums.ParseMode.HTML
    )


# ── /api all delete ───────────────────────────────────────────────────────────
@app.on_message(filters.command("api") & filters.user(config.OWNER_ID))
async def api_cmd(client: Client, message: Message):
    if [word.lower() for word in message.command[1:]] != ["all", "delete"]:
        return await message.reply_text(
            "Card အားလုံးဖျက်ရန် <code>/api all delete</code>", parse_mode=enums.ParseMode.HTML
        )
    cards = await waifudb.count_documents({})
    holders = len(await usercardsdb.distinct("user_id"))
    await message.reply_text(
        f"⚠️ <b>Card အားလုံး ဖျက်မှာ သေချာပါသလား?</b>\n\n"
        f"🎴 Bot card : <b>{cards}</b>\n"
        f"👥 Harem ရှိတဲ့ user (owner ပါ) : <b>{holders}</b>\n\n"
        "Card အသစ်တွေ ID 1 ကနေ ပြန်စပါမယ်။ Coin နဲ့ title မထိပါ။\n"
        "မဖျက်ခင် backup file ကို owner DM ကို ပို့ပေးပါမယ်။",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=_confirm_keyboard("wipe", _new_token("wipe", 0)),
    )


async def _backup_file() -> io.BytesIO:
    data = {
        "waifus": await waifudb.find({}).to_list(None),
        "collections": await collectiondb.find(
            {}, {"user_id": 1, "waifus": 1, "favourites": 1}
        ).to_list(None),
        "user_cards": await usercardsdb.find({}).to_list(None),
        "harem": await haremdb.find({}).to_list(None),
        "favourites": await favdb.find({}).to_list(None),
    }
    handle = io.BytesIO(json.dumps(data, default=str, ensure_ascii=False).encode())
    handle.name = f"cards-backup-{datetime.utcnow():%Y%m%d-%H%M%S}.json"
    return handle


async def wipe_all_cards() -> None:
    from YUKIWAFUS.modules.WAIFU.gift import gift_lock
    from YUKIWAFUS.modules.WAIFU.spawn import active_spawns
    from YUKIWAFUS.modules.WAIFU.trade import trade_lock

    active_spawns.clear()
    await waifudb.delete_many({})
    await clear_cards()
    for collection in (haremdb, favdb, tradedb, giftdb, backupdb):
        await collection.delete_many({})  # backupdb remembers IDs already sent
    trade_lock.clear()
    gift_lock.clear()


@app.on_callback_query(filters.regex(r"^wipe:(yes|no):[a-f0-9]+$"))
async def wipe_confirm(client: Client, cq: CallbackQuery):
    if not await _owner_only(cq):
        return
    _, choice, token = cq.data.split(":")
    valid = _take_token(token, "wipe") is not None
    await cq.answer()
    if choice == "no":
        return await cq.message.edit_text("❌ မဖျက်တော့ပါ။")
    if not valid:
        return await cq.message.edit_text("⌛ အချိန်ကုန်ပါပြီ။ /api all delete ပြန်ရိုက်ပါ။")

    from YUKIWAFUS.modules.ADMIN import backup

    if backup._backup_task and not backup._backup_task.done():
        return await cq.message.edit_text("⚠️ Backup run နေပါတယ်။ /backupstop အရင်လုပ်ပါ။")

    await cq.message.edit_text("⏳ Backup လုပ်ပြီး ဖျက်နေပါတယ်...")
    try:
        await client.send_document(
            config.OWNER_ID, await _backup_file(), caption="🗂 မဖျက်ခင် card backup"
        )
    except Exception as exc:
        LOGGER.warning("Card wipe cancelled, backup not sent: %s", exc)
        return await cq.message.edit_text(
            "❌ Backup မပို့နိုင်လို့ ဘာမှ မဖျက်ပါ။ Bot DM မှာ /start နှိပ်ပြီး ပြန်ကြိုးစားပါ။"
        )
    await wipe_all_cards()
    await cq.message.edit_text("✅ Card အားလုံး ဖျက်ပြီးပါပြီ။ /addwaifu နဲ့ ထည့်ရင် ID 1 ကနေ စပါမယ်။")
