"""Raw Telegram Bot API helper (needed for coloured / custom-emoji buttons)."""

import json
import os
import re

import aiohttp

import config
from YUKIWAFUS.Logging import LOGGER


def bot_api_html(text: str) -> str:
    """Translate Pyrogram-only HTML tags into the ones the Bot API accepts."""
    text = re.sub(r"<emoji id=(['\"]?)(\d+)\1>", r'<tg-emoji emoji-id="\2">', text)
    text = text.replace("</emoji>", "</tg-emoji>")
    return text.replace("<spoiler>", "<tg-spoiler>").replace("</spoiler>", "</tg-spoiler>")


def link(value) -> str | None:
    """Turn a configured chat value (URL, @name or name) into a button URL."""
    value = str(value or "").strip()
    if value.startswith(("http://", "https://", "tg://")):
        return value
    value = value.removeprefix("t.me/").lstrip("@")
    return f"https://t.me/{value}" if value else None


def _plain_markup(markup: dict) -> dict:
    return {"inline_keyboard": [
        [{k: v for k, v in b.items() if k not in ("style", "icon_custom_emoji_id")} for b in row]
        for row in markup["inline_keyboard"]
    ]}


def _form(payload: dict, files: dict) -> aiohttp.FormData:
    """Multipart body, needed to upload a file from disk."""
    form = aiohttp.FormData()
    for key, value in payload.items():
        form.add_field(key, value if isinstance(value, str) else json.dumps(value))
    for key, path in files.items():
        with open(path, "rb") as handle:
            form.add_field(key, handle.read(), filename=os.path.basename(path))
    return form


async def _post(method: str, payload: dict, files: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/{method}"
    try:
        async with aiohttp.ClientSession() as session:
            body = {"data": _form(payload, files)} if files else {"json": payload}
            async with session.post(url, **body) as resp:
                return await resp.json()
    except Exception as exc:
        return {"ok": False, "description": type(exc).__name__}


async def bot_api(method: str, payload: dict, files: dict | None = None) -> dict:
    payload = dict(payload)
    for key in ("text", "caption"):
        if payload.get("parse_mode") == "HTML" and payload.get(key):
            payload[key] = bot_api_html(payload[key])

    result = await _post(method, payload, files)
    # Effects and button styling are optional extras that Telegram may refuse;
    # retry without them so the message and its buttons still arrive.
    if not result.get("ok") and "message_effect_id" in payload:
        payload.pop("message_effect_id")
        result = await _post(method, payload, files)
    if not result.get("ok") and "reply_markup" in payload:
        payload["reply_markup"] = _plain_markup(payload["reply_markup"])
        result = await _post(method, payload, files)
    if not result.get("ok"):
        LOGGER.warning("Bot API %s failed: %s", method, result.get("description"))
    return result
