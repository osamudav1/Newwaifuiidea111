from pathlib import Path

from pyrogram import Client, enums, filters
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

import config
from YUKIWAFUS import app
from YUKIWAFUS.utils.botapi import bot_api, link
from YUKIWAFUS.utils.helpers import sc

# ══════════════════════════════════════════════════════════════════════════════
# ✅ RAW BOT API HELPERS  (same pattern as start.py)
# ══════════════════════════════════════════════════════════════════════════════
async def _raw_edit(message, text: str, markup: list) -> bool:
    """Edit a help message, whether it is a photo (caption) or plain text."""
    field = "caption" if message.photo else "text"
    res = await bot_api("editMessageCaption" if message.photo else "editMessageText", {
        "chat_id":      message.chat.id,
        "message_id":   message.id,
        field:          text,
        "parse_mode":   "HTML",
        "reply_markup": {"inline_keyboard": markup},
    })
    return res.get("ok", False)


# ── Colored button builder (same as start.py) ─────────────────────────────────
def btn(
    text: str,
    callback_data: str = None,
    url: str            = None,
    style: str          = None,
    emoji_id: str       = None,
) -> dict:
    b = {"text": text}
    if callback_data:
        b["callback_data"] = callback_data
    if not callback_data:
        u = link(url)
        if not u:
            return None  # e.g. SUPPORT_CHAT is not configured
        b["url"] = u
    if style in ("primary", "success", "danger"):
        b["style"] = style
    if emoji_id:
        b["icon_custom_emoji_id"] = str(emoji_id)
    return b


# ══════════════════════════════════════════════════════════════════════════════
# ✅ HELP CATEGORIES — text content
# ══════════════════════════════════════════════════════════════════════════════
_HELP = {

    "waifu": (
        "┌─── ˹ <b>ᴡᴀɪғᴜ ᴄᴏᴍᴍᴀɴᴅs</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='6291837599254322363'>🌸</emoji> "
        "<b>/hclaim</b> — <code>ᴄʟᴀɪᴍ ʏᴏᴜʀ ᴅᴀɪʟʏ ᴡᴀɪғᴜ + ᴄᴏɪɴs</code>\n"
        "<emoji id='6294063539069917326'>⚡</emoji> "
        "<b>/guess</b> <code>&lt;name&gt;</code> — <code>ɢᴜᴇss sᴘᴀᴡɴᴇᴅ ᴡᴀɪғᴜ</code>\n"
        "<emoji id='6294063539069917326'>🔎</emoji> "
        "<b>/w</b> / <b>.w</b> — <code>ʀᴇᴘʟʏ ᴛᴏ ᴀ sᴘᴀᴡɴ ᴛᴏ sᴇᴇ ɪᴛs ɴᴀᴍᴇ</code>\n"
        "<emoji id='5249244862359812334'>📚</emoji> "
        "<b>/harem</b> — <code>ᴠɪᴇᴡ ʏᴏᴜʀ ᴡᴀɪғᴜ ᴄᴏʟʟᴇᴄᴛɪᴏɴ</code>\n"
        "<emoji id='6291837599254322363'>💖</emoji> "
        "<b>/fav</b> <code>&lt;waifu_id&gt;</code> — <code>ᴀᴅᴅ ᴛᴏ ғᴀᴠᴏᴜʀɪᴛᴇs</code>\n"
        "<emoji id='5238162283368035495'>🎴</emoji> "
        "<b>/spawnon</b> / <b>/spawnoff</b> — <code>ᴛᴏɢɢʟᴇ ᴡᴀɪғᴜ sᴘᴀᴡɴ</code>\n"
        "<emoji id='6294063539069917326'>🔍</emoji> "
        "<b>/search</b> — <code>sᴇᴀʀᴄʜ ᴡᴀɪғᴜs ɪɴ ᴅᴀᴛᴀʙᴀsᴇ</code>\n"
        "<emoji id='5249244862359812334'>🧾</emoji> "
        "<b>/check</b> <code>&lt;id&gt;</code> — <code>ᴄʜᴀʀᴀᴄᴛᴇʀ + ᴛᴏᴘ 𝟷𝟶 ᴄᴀᴛᴄʜᴇʀs</code>"
        "</blockquote>"
    ),

    "battle": (
        "┌─── ˹ <b>ʙᴀᴛᴛʟᴇ ᴄᴏᴍᴍᴀɴᴅs</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='6294023338176028117'>⚔️</emoji> "
        "<b>/battle</b> — <code>ʀᴇᴘʟʏ ᴛᴏ ᴄʜᴀʟʟᴇɴɢᴇ ᴀ ᴜsᴇʀ</code>\n"
        "<emoji id='6291835288561917135'>🏆</emoji> "
        "<b>/battlestats</b> — <code>ᴠɪᴇᴡ ʏᴏᴜʀ ʙᴀᴛᴛʟᴇ ʀᴇᴄᴏʀᴅ</code>\n\n"
        "<emoji id='6001602353843672777'>💡</emoji> "
        "<i>ʙᴀᴛᴛʟᴇ ᴜsᴇs ʏᴏᴜʀ ʜɪɢʜᴇsᴛ ʀᴀʀɪᴛʏ ᴡᴀɪғᴜ\n"
        "ᴡɪɴɴᴇʀ ᴇᴀʀɴs ᴄᴏɪɴs ᴀᴜᴛᴏᴍᴀᴛɪᴄᴀʟʟʏ~</i>"
        "</blockquote>"
    ),

    "economy": (
        "┌─── ˹ <b>ᴇᴄᴏɴᴏᴍʏ ᴄᴏᴍᴍᴀɴᴅs</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='6291837599254322363'>🌸</emoji> "
        "<b>/balance</b> — <code>ᴄʜᴇᴄᴋ sᴀᴋᴜʀᴀ ᴄᴏɪɴ ʙᴀʟᴀɴᴄᴇ</code>\n"
        "<emoji id='5249244862359812334'>💸</emoji> "
        "<b>/pay</b> <code>&lt;amount&gt;</code> — <code>sᴇɴᴅ ᴄᴏɪɴs ᴛᴏ ᴜsᴇʀ</code>\n"
        "<emoji id='6294063539069917326'>⚡</emoji> "
        "<b>/daily</b> — <code>ᴄʟᴀɪᴍ sᴛʀᴇᴀᴋ ʙᴏɴᴜs ᴄᴏɪɴs</code>\n"
        "<emoji id='6294023338176028117'>🎁</emoji> "
        "<b>/gift</b> <code>&lt;waifu_id&gt;</code> — <code>ɢɪғᴛ ᴀ ᴡᴀɪғᴜ ᴛᴏ ᴜsᴇʀ</code>\n"
        "<emoji id='5262770659267735289'>🔀</emoji> "
        "<b>/trade</b> <code>&lt;my_id&gt; &lt;their_id&gt;</code> — <code>ᴛʀᴀᴅᴇ ᴡᴀɪғᴜs</code>\n"
        "<emoji id='6291835288561917135'>🛒</emoji> "
        "<b>/shop</b> — <code>ʙʀᴏᴡsᴇ ᴛʜᴇ ᴡᴀɪғᴜ sʜᴏᴘ</code>\n"
        "</blockquote>"
    ),

    "rank": (
        "┌─── ˹ <b>ʀᴀɴᴋ & ᴛᴏᴘ</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='6291835288561917135'>🏆</emoji> "
        "<b>/rank</b> — <code>ɢʟᴏʙᴀʟ ᴡᴀɪғᴜ / ᴄᴏɪɴ ʟᴇᴀᴅᴇʀʙᴏᴀʀᴅ</code>\n"
        "<emoji id='6294023338176028117'>📊</emoji> "
        "<b>/ctop</b> — <code>ᴛᴏᴘ ɢʀᴏᴜᴘs ʙʏ ᴡᴀɪғᴜ ᴄᴏᴜɴᴛ</code>\n"
        "<emoji id='6291837599254322363'>🌸</emoji> "
        "<b>/top</b> — <code>ᴛᴏᴘ ᴄᴏɪɴ ʜᴏʟᴅᴇʀs</code>\n\n"
        "<emoji id='6001602353843672777'>💡</emoji> "
        "<i>ʀᴀɴᴋ ʜᴀs 4 ᴛᴀʙs — ᴡᴀɪғᴜs, ᴄᴏɪɴs,\n"
        "ɢᴜᴇssᴇʀs & ɢʀᴏᴜᴘs~</i>"
        "</blockquote>"
    ),

    "profile": (
        "┌─── ˹ <b>ᴘʀᴏғɪʟᴇ & ᴛɪᴛʟᴇs</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='5249244862359812334'>🪪</emoji> "
        "<b>/profile</b> — <code>ᴠɪᴇᴡ ʏᴏᴜʀ ᴘʀᴏғɪʟᴇ ᴄᴀʀᴅ</code>\n"
        "<emoji id='6291837599254322363'>👑</emoji> "
        "<b>/title</b> — <code>ᴠɪᴇᴡ & ᴇǫᴜɪᴘ ᴛɪᴛʟᴇs</code>\n"
        "<emoji id='6294063539069917326'>🏷</emoji> "
        "<b>/buytitle</b> <code>&lt;title&gt;</code> — <code>ʙᴜʏ ᴀ ᴛɪᴛʟᴇ</code>\n"
        "<emoji id='5262770659267735289'>✨</emoji> "
        "<b>/equip</b> <code>&lt;title&gt;</code> — <code>ᴇǫᴜɪᴘ ᴀ ᴛɪᴛʟᴇ</code>\n"
        "<emoji id='6294023338176028117'>🔓</emoji> "
        "<b>/unequip</b> — <code>ʀᴇᴍᴏᴠᴇ ᴇǫᴜɪᴘᴘᴇᴅ ᴛɪᴛʟᴇ</code>"
        "</blockquote>"
    ),

    "tools": (
        "┌─── ˹ <b>ᴛᴏᴏʟs</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='6294063539069917326'>⚡</emoji> "
        "<b>/ping</b> — <code>ʙᴏᴛ ᴘɪɴɢ & sʏsᴛᴇᴍ sᴛᴀᴛs</code>\n"
        "<emoji id='5249244862359812334'>📈</emoji> "
        "<b>/botstats</b> — <code>ɢʟᴏʙᴀʟ ʙᴏᴛ sᴛᴀᴛɪsᴛɪᴄs</code>"
        "</blockquote>"
    ),

    "admin": (
        "┌─── ˹ <b>ᴀᴅᴍɪɴ ᴄᴏᴍᴍᴀɴᴅs</b> ˼ ───●\n\n"
        "<blockquote>"
        "<emoji id='6294023338176028117'>🌸</emoji> "
        "<b>/addwaifu</b> — <code>ᴘʜᴏᴛᴏ → ɴᴀᴍᴇ → ʀᴀʀɪᴛʏ → ᴛᴀɢ → ᴄᴏɴғɪʀᴍ</code>\n"
        "<emoji id='6291835288569917326'>🖼</emoji> "
        "<b>/setwelcome</b> / <b>/delwelcome</b> / <b>/resetwelcome</b> — <code>ᴍᴀɴᴀɢᴇ ᴡᴇʟᴄᴏᴍᴇ ᴘʜᴏᴛᴏ</code>\n"
        "<emoji id='5262770659267735289'>👑</emoji> "
        "<b>/addsudo</b> / <b>/rmsudo</b> — <code>ᴍᴀɴᴀɢᴇ sᴜᴅᴏ ᴜsᴇʀs</code>\n"
        "<emoji id='6294023338176028117'>🎁</emoji> "
        "<b>/ccgift</b> <code>&lt;card_id&gt;</code> — <code>ʀᴇᴘʟʏ ᴛᴏ ɢɪᴠᴇ ᴀ ᴄᴀʀᴅ</code>\n"
        "<emoji id='6294063539069917326'>📋</emoji> "
        "<b>/cinfo</b> — <code>ʀᴇᴘʟʏ ᴛᴏ sᴇᴇ ᴀ ᴜsᴇʀ</code>\n"
        "<emoji id='5998834801472182366'>🗑</emoji> "
        "<b>/api all delete</b> — <code>ᴅᴇʟᴇᴛᴇ ᴇᴠᴇʀʏ ᴄᴀʀᴅ</code>\n"
        "<emoji id='6294063539069917326'>📢</emoji> "
        "<b>/broadcast</b> — <code>ʙʀᴏᴀᴅᴄᴀsᴛ ᴛᴏ ᴀʟʟ ᴜsᴇʀs</code>\n"
        "<emoji id='5998834801472182366'>❌</emoji> "
        "<b>/gban</b> / <b>/ungban</b> — <code>ɢʟᴏʙᴀʟ ʙᴀɴ ᴜsᴇʀ</code>\n"
        "<emoji id='6291837599254322363'>🏷</emoji> "
        "<b>/addtitle</b> / <b>/deltitle</b> — <code>ᴍᴀɴᴀɢᴇ ᴛɪᴛʟᴇs</code>\n"
        "<emoji id='6001483331709966655'>💰</emoji> "
        "<b>/addcoins</b> / <b>/deduct</b> — <code>ᴍᴀɴᴀɢᴇ ᴄᴏɪɴs</code>\n"
        "<emoji id='6291835288561917135'>⚡</emoji> "
        "<b>/fspawn</b> — <code>ғᴏʀᴄᴇ sᴘᴀᴡɴ ᴀ ᴡᴀɪғᴜ</code>\n"
        "<emoji id='6294023338176028117'>🔧</emoji> "
        "<b>/setspawn</b> <code>&lt;n&gt;</code> — <code>sᴘᴀᴡɴ ᴇᴠᴇʀʏ ɴ ᴍᴇssᴀɢᴇs</code>\n"
        "<emoji id='5249244862359812334'>📈</emoji> "
        "<b>/stats</b> / <b>/chatlog</b> — <code>sᴛᴀᴛs & ᴄʜᴀᴛ ʟᴏɢ</code>"
        "</blockquote>"
    ),
}

# ══════════════════════════════════════════════════════════════════════════════
# ✅ HELP MAIN PANEL CAPTION
# ══════════════════════════════════════════════════════════════════════════════
_HELP_CAPTION = (
    "┌─── ˹ <b>ʜᴇʟᴘ ᴍᴇɴᴜ</b> ˼ ───●\n\n"
    "<blockquote>"
    "<emoji id='6291837599254322363'>🌸</emoji> "
    "<b>ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ ᴏsᴀᴍᴜ ʜᴇʟᴘ!</b>\n\n"
    "<emoji id='6294063539069917326'>⚡</emoji> "
    "ᴄʜᴏᴏsᴇ ᴀ ᴄᴀᴛᴇɢᴏʀʏ ʙᴇʟᴏᴡ ᴛᴏ sᴇᴇ ᴄᴏᴍᴍᴀɴᴅs~"
    "</blockquote>\n\n"
    "•──────────────────────•\n"
    "<blockquote>"
    "<b><emoji id='6294023338176028117'>💀</emoji> "
    "✦ᴘᴏᴡєʀєᴅ ʙʏ » "
    "<a href='https://t.me/osamu1123'>"
    "<spoiler>── ᴏsᴀᴍᴜ ──</spoiler>"
    "</a></b>"
    "</blockquote>\n"
    "•──────────────────────•"
)

# ══════════════════════════════════════════════════════════════════════════════
# ✅ BUTTON PANELS
# ══════════════════════════════════════════════════════════════════════════════
def _help_main_panel(viewer_id: int, back_to_start: bool = False) -> list:
    """Main help category grid — raw list for Bot API."""
    rows = [
        [
            btn("🎴 ᴡᴀɪғᴜ",    callback_data="help_cat waifu",   style="primary",  emoji_id="6291837599254322363"),
            btn("⚔️ ʙᴀᴛᴛʟᴇ",   callback_data="help_cat battle",  style="danger",   emoji_id="6294023338176028117"),
            btn("💰 ᴇᴄᴏɴᴏᴍʏ",  callback_data="help_cat economy", style="success",  emoji_id="5249244862359812334"),
        ],
        [
            btn("🏆 ʀᴀɴᴋ",      callback_data="help_cat rank",    style="primary",  emoji_id="6291835288561917135"),
            btn("🪪 ᴘʀᴏғɪʟᴇ",  callback_data="help_cat profile", style="primary",  emoji_id="5262770659267735289"),
            btn("🛠 ᴛᴏᴏʟs",     callback_data="help_cat tools",   style="primary",  emoji_id="6294063539069917326"),
        ],
        [
            btn("👑 ᴀᴅᴍɪɴ",     callback_data="help_cat admin",   style="danger",   emoji_id="6294063539069917326")
            if viewer_id == config.OWNER_ID else None,
            btn("💬 sᴜᴘᴘᴏʀᴛ",  url=config.SUPPORT_CHAT,          style="success",  emoji_id="5206523956537865948"),
        ],
    ]
    # Bottom row
    if back_to_start:
        rows.append([
            btn("🏠 ʜᴏᴍᴇ",   callback_data="back_to_start_home", style="primary"),
            btn("✖ ᴄʟᴏsᴇ",   callback_data="help_close",          style="danger"),
        ])
    else:
        rows.append([
            btn("✖ ᴄʟᴏsᴇ",   callback_data="help_close",          style="danger"),
        ])
    return [[b for b in row if b] for row in rows]


def _help_back_panel() -> list:
    """Back button from individual category → back to help main."""
    return [[
        btn("« ʙᴀᴄᴋ",  callback_data="waifu_help",  style="primary",  emoji_id="5238162283368035495"),
        btn("✖ ᴄʟᴏsᴇ", callback_data="help_close",  style="danger"),
    ]]


# ══════════════════════════════════════════════════════════════════════════════
# ✅ /help — PRIVATE
# ══════════════════════════════════════════════════════════════════════════════
@app.on_message(filters.command("help") & filters.private)
async def help_private_cmd(client: Client, message: Message):
    try:
        await message.delete()
    except Exception:
        pass
    await send_help(message.chat.id)


_HELP_PHOTO = str(Path(__file__).resolve().parents[2] / "assets" / "help.jpg")
_help_file_id = None


async def send_help(chat_id: int) -> None:
    payload = {
        "chat_id":      chat_id,
        "parse_mode":   "HTML",
        "reply_markup": {"inline_keyboard": _help_main_panel(chat_id, back_to_start=False)},
    }
    photo = {**payload, "caption": _HELP_CAPTION, "has_spoiler": True}
    global _help_file_id
    if _help_file_id:
        res = await bot_api("sendPhoto", {**photo, "photo": _help_file_id})
    else:
        res = await bot_api("sendPhoto", photo, files={"photo": _HELP_PHOTO})
    if res.get("ok"):
        sizes = res["result"].get("photo") or []
        if sizes:
            _help_file_id = sizes[-1]["file_id"]  # upload only once
        return
    await bot_api("sendMessage", {**payload, "text": _HELP_CAPTION})


# ══════════════════════════════════════════════════════════════════════════════
# ✅ /help — GROUP
# ══════════════════════════════════════════════════════════════════════════════
@app.on_message(filters.command("help") & filters.group)
async def help_group_cmd(client: Client, message: Message):
    try:
        bot_username = (await client.get_me()).username or ""
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "˹ ʜᴇʟᴘ ɪɴ ᴅᴍ ˼",
                url=f"https://t.me/{bot_username}?start=help",
            )
        ]]) if bot_username else None

        await message.reply_text(
            f"<blockquote>"
            f"<emoji id='6291837599254322363'>🌸</emoji> "
            f"<b>{sc('Help is available in DM')}!</b>"
            f"</blockquote>\n\n"
            f"<i>{sc('Click the button below to get full help menu')}~</i>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=keyboard,
        )
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
# ✅ "˹ ʜᴇʟᴘ ˼" BUTTON from start.py → opens help panel (edit caption)
# ══════════════════════════════════════════════════════════════════════════════
@app.on_callback_query(filters.regex("^waifu_help$"))
async def help_main_cb(client, cq):
    try:
        await cq.answer("🌸 Help Menu", show_alert=False)
    except Exception:
        pass

    await _raw_edit(cq.message, _HELP_CAPTION, _help_main_panel(cq.from_user.id, back_to_start=True))


# ══════════════════════════════════════════════════════════════════════════════
# ✅ CATEGORY BUTTON → show commands
# ══════════════════════════════════════════════════════════════════════════════
@app.on_callback_query(filters.regex("^help_cat "))
async def help_category_cb(client: Client, cq: CallbackQuery):
    cat = cq.data.split(None, 1)[1].strip()
    text = _HELP.get(cat)
    if cat == "admin" and cq.from_user.id != config.OWNER_ID:
        return await cq.answer()  # button on an old message

    if not text:
        return await cq.answer(sc("Unknown category!"), show_alert=True)

    try:
        await cq.answer(show_alert=False)
    except Exception:
        pass

    await _raw_edit(cq.message, text, _help_back_panel())


# ══════════════════════════════════════════════════════════════════════════════
# ✅ CLOSE BUTTON → delete message
# ══════════════════════════════════════════════════════════════════════════════
@app.on_callback_query(filters.regex("^help_close$"))
async def help_close_cb(client: Client, cq: CallbackQuery):
    try:
        await cq.answer(show_alert=False)
        await cq.message.delete()
    except Exception:
        pass
