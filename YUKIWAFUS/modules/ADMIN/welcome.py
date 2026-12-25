import time

from pyrogram import Client, StopPropagation, enums, filters
from pyrogram.types import Message

import config
from YUKIWAFUS import app
from YUKIWAFUS.Logging import LOGGER
from YUKIWAFUS.utils.access import admin_ids


def _get_onoffdb():
    """Load the settings collection only when a welcome command is used."""
    from YUKIWAFUS.database.Mangodb import onoffdb
    return onoffdb

WELCOME_KEY = "welcome_photo"
SESSION_TTL = 300
_PENDING_SETWELCOME: dict[tuple[int, int], float] = {}


def _key(message: Message) -> tuple[int, int] | None:
    if not message.from_user:
        return None
    return message.chat.id, message.from_user.id


def _is_admin(message: Message) -> bool:
    user = message.from_user
    return bool(user and user.id in admin_ids())


def _pending_is_active(key: tuple[int, int] | None) -> bool:
    if key is None:
        return False
    created_at = _PENDING_SETWELCOME.get(key)
    if created_at is None:
        return False
    if time.monotonic() - created_at > SESSION_TTL:
        _PENDING_SETWELCOME.pop(key, None)
        return False
    return True


async def _current_photo():
    try:
        onoffdb = _get_onoffdb()
        override = await onoffdb.find_one({"key": WELCOME_KEY})
        if override is not None:
            value = str(override.get("value", "")).strip()
            if value.lower() in {"", "disabled", "none", "off"}:
                return None
            return value
    except Exception as exc:
        LOGGER.exception("Welcome photo lookup failed: %s", exc)
    return None


async def _save_photo(message: Message, photo_file_id: str):
    try:
        onoffdb = _get_onoffdb()
        await onoffdb.update_one(
            {"key": WELCOME_KEY},
            {
                "$set": {
                    "key": WELCOME_KEY,
                    "value": photo_file_id,
                    "updated_by": message.from_user.id,
                    "updated_at": time.time(),
                }
            },
            upsert=True,
        )
        await message.reply_text(
            "✅ Welcome photo အသစ်ကို သိမ်းပြီးပါပြီ။ နောက်တစ်ကြိမ် <code>/start</code> မှာ အသစ်ကို သုံးပါမယ်။",
            parse_mode=enums.ParseMode.HTML,
        )
        return True
    except Exception as exc:
        LOGGER.exception("Welcome photo save failed: %s", exc)
        await message.reply_text("❌ Welcome photo သိမ်းမရပါ။ Database ကို စစ်ဆေးပါ။")
        return False


@app.on_message(filters.command(["setwelcome", "addwelcome", "setwelcomephoto", "welcomephoto"]))
async def set_welcome_photo(client: Client, message: Message):
    if not _is_admin(message):
        return await message.reply_text("⛔ Only the owner or sudo users can change the welcome photo.")

    key = _key(message)
    if key is not None:
        _PENDING_SETWELCOME.pop(key, None)

    source = message.reply_to_message or message
    photo = getattr(source, "photo", None)
    if photo:
        return await _save_photo(message, photo.file_id)

    if key is not None:
        _PENDING_SETWELCOME[key] = time.monotonic()
    await message.reply_text(
        "📷 Welcome photo အဖြစ်သတ်မှတ်မည့် photo ကို အခု ပို့ပါ။\n"
        "ဒီ message ကို reply လုပ်ပြီး ပို့စရာမလိုပါ။ ၅ မိနစ်အတွင်း photo တစ်ပုံ ပို့ပါ။\n"
        "ရပ်လိုပါက <code>/cancel</code> ပို့ပါ။",
        parse_mode=enums.ParseMode.HTML,
    )


# This runs before the generic addwaifu photo handler. It only stops propagation
# when the owner/admin has explicitly started a /setwelcome photo session.
@app.on_message(filters.photo | filters.video, group=-1)
async def set_welcome_media_handler(client: Client, message: Message):
    key = _key(message)
    caption = (getattr(message, "caption", "") or "").strip().split()
    caption_command = caption[0].split("@", 1)[0].lower() if caption else ""
    is_setwelcome_caption = caption_command in {
        "/setwelcome", "/addwelcome", "/setwelcomephoto", "/welcomephoto"
    }
    if not _is_admin(message) or (not _pending_is_active(key) and not is_setwelcome_caption):
        return

    _PENDING_SETWELCOME.pop(key, None)
    if not message.photo:
        await message.reply_text("❌ Welcome setting အတွက် photo ပဲ ပို့ပါ။ Video မရပါ။")
        raise StopPropagation

    await _save_photo(message, message.photo.file_id)
    raise StopPropagation


_has_welcome_session = filters.create(lambda _, __, m: _pending_is_active(_key(m)))


@app.on_message(filters.command(["cancel"]) & filters.private & _has_welcome_session)
async def cancel_welcome_session(client: Client, message: Message):
    key = _key(message)
    if key in _PENDING_SETWELCOME:
        _PENDING_SETWELCOME.pop(key, None)
        return await message.reply_text("❌ Welcome photo setting ကို ရပ်လိုက်ပါပြီ။")


@app.on_message(filters.command(["delwelcome", "deletewelcome", "removewelcome"]))
async def delete_welcome_photo(client: Client, message: Message):
    if not _is_admin(message):
        return await message.reply_text("⛔ Only the owner or sudo users can change the welcome photo.")
    key = _key(message)
    if key is not None:
        _PENDING_SETWELCOME.pop(key, None)
    try:
        onoffdb = _get_onoffdb()
        await onoffdb.update_one(
            {"key": WELCOME_KEY},
            {"$set": {"value": "disabled", "updated_by": message.from_user.id, "updated_at": time.time()}},
            upsert=True,
        )
        await message.reply_text(
            "🗑 Welcome photo ကို ဖျက်ထားပါပြီ။ <code>/start</code> မှာ photo မပါဘဲ text panel ပြပါမယ်။",
            parse_mode=enums.ParseMode.HTML,
        )
    except Exception as exc:
        LOGGER.exception("Welcome photo delete failed: %s", exc)
        await message.reply_text("❌ Welcome photo ဖျက်မရပါ။ Database ကို စစ်ဆေးပါ။")


@app.on_message(filters.command(["resetwelcome", "defaultwelcome"]))
async def reset_welcome_photo(client: Client, message: Message):
    if not _is_admin(message):
        return await message.reply_text("⛔ Only the owner or sudo users can change the welcome photo.")
    key = _key(message)
    if key is not None:
        _PENDING_SETWELCOME.pop(key, None)
    try:
        onoffdb = _get_onoffdb()
        # delete_many handles stale duplicate rows from earlier deployments too.
        await onoffdb.delete_many({"key": WELCOME_KEY})
        await message.reply_text(
            "♻️ Welcome photo ကို default config photo သို့ reset လုပ်ပြီးပါပြီ။",
            parse_mode=enums.ParseMode.HTML,
        )
    except Exception as exc:
        LOGGER.exception("Welcome photo reset failed: %s", exc)
        await message.reply_text("❌ Welcome photo reset မလုပ်နိုင်ပါ။ Database ကို စစ်ဆေးပါ။")


@app.on_message(filters.command(["welcome", "welcomepreview"]))
async def preview_welcome_photo(client: Client, message: Message):
    if not _is_admin(message):
        return await message.reply_text("⛔ Only the owner or sudo users can view the welcome photo.")
    photo = await _current_photo()
    if photo:
        return await message.reply_photo(photo=photo, caption="🖼 Current custom welcome photo")
    return await message.reply_text(
        "ℹ️ Custom welcome photo မသတ်မှတ်ထားပါ။ <code>/start</code> မှာ config default photo သုံးပါမယ်။",
        parse_mode=enums.ParseMode.HTML,
    )
