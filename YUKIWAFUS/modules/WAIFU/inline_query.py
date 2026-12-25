import re
from html import escape

from cachetools import TTLCache
from pyrogram import Client, enums
from pyrogram.types import (
    InlineQuery,
    InlineQueryResultArticle,
    InlineQueryResultCachedPhoto,
    InlineQueryResultPhoto,
    InputTextMessageContent,
)

from YUKIWAFUS import app
from YUKIWAFUS.database.Mangodb import usercardsdb
from YUKIWAFUS.utils.api import find_waifu, get_waifu_list

RESULTS_PER_PAGE  = 30
CACHE_TTL_GLOBAL  = 120

_global_cache: TTLCache = TTLCache(maxsize=500,  ttl=CACHE_TTL_GLOBAL)

RARITY_EMOJI = {
    "Common":    "⚪",
    "Uncommon":  "🟢",
    "Rare":      "🔵",
    "Epic":      "🟣",
    "Legendary": "🟡",
    "Mythic":    "🔴",
}


async def _get_user_page(user_id: int, search: str, offset: int) -> list:
    query: dict = {"user_id": user_id}
    if search:
        match = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{f: match} for f in ("name", "rarity", "event", "event_tag", "anime_name", "anime")]
    return await (
        usercardsdb.find(query, {"_id": 0})
        .sort([("rarity", 1), ("name", 1)])
        .skip(offset)
        .limit(RESULTS_PER_PAGE)
        .to_list(RESULTS_PER_PAGE)
    )


async def _search_global(name: str) -> list:
    key = f"g:{name.lower()}"
    if key in _global_cache:
        return _global_cache[key]
    results = await find_waifu(name) or []
    _global_cache[key] = results
    return results


async def _get_all_global() -> list:
    key = "g:all"
    if key in _global_cache:
        return _global_cache[key]
    results = await get_waifu_list(skip=0, limit=100) or []
    _global_cache[key] = results
    return results


def _build_collection_caption(waifu: dict, owner_name: str, count: int) -> str:
    rarity   = waifu.get("rarity", "Common")
    emoji    = RARITY_EMOJI.get(rarity, "◈")
    waifu_id = waifu.get("waifu_id", "N/A")
    anime_name = waifu.get("anime_name", waifu.get("anime", "Unknown"))
    event = waifu.get("event", waifu.get("event_tag", "Standard"))
    marker = " [🎞️]" if (waifu.get("video") or waifu.get("video_id") or waifu.get("video_url") or waifu.get("animation")) else ""
    return (
        f"<blockquote>"
        f"<b>🌸 {escape(owner_name)}'s Collection</b>"
        f"</blockquote>\n\n"
        f"<b>📛 Name :</b> {escape(waifu.get('name', '?'))}{marker}\n"
        f"<b>🎬 Anime :</b> {escape(anime_name)}\n"
        f"<b>{emoji} Rarity :</b> {rarity}\n"
        f"<b>🏷 Event :</b> {escape(event)}\n"
        f"<b>🆔 ID :</b> <code>{waifu_id}</code>\n"
        f"<b>✖ Count :</b> ×{count}"
    )


def _build_global_caption(waifu: dict) -> str:
    rarity   = waifu.get("rarity", "Common")
    emoji    = RARITY_EMOJI.get(rarity, "◈")
    waifu_id = waifu.get("waifu_id", "N/A")
    anime_name = waifu.get("anime_name", waifu.get("anime", "Unknown"))
    event = waifu.get("event", waifu.get("event_tag", "Standard"))
    marker = " [🎞️]" if (waifu.get("video") or waifu.get("video_id") or waifu.get("video_url") or waifu.get("animation")) else ""
    return (
        f"<blockquote>"
        f"<b>🌸 Waifu Info</b>"
        f"</blockquote>\n\n"
        f"<b>📛 Name :</b> {escape(waifu.get('name', '?'))}{marker}\n"
        f"<b>🎬 Anime :</b> {escape(anime_name)}\n"
        f"<b>{emoji} Rarity :</b> {rarity}\n"
        f"<b>🏷 Event :</b> {escape(event)}\n"
        f"<b>🆔 ID :</b> <code>{waifu_id}</code>"
    )


def _photo_result(image: str, **kwargs):
    """Cards are stored as a web URL or as a Telegram file_id."""
    if image.startswith(("http://", "https://")):
        return InlineQueryResultPhoto(photo_url=image, thumb_url=image, **kwargs)
    return InlineQueryResultCachedPhoto(photo_file_id=image, **kwargs)


def _empty_result() -> list:
    return [
        InlineQueryResultArticle(
            title="🌸 Search waifus...",
            description="Type a name to search globally, or use col.<user_id> for a collection",
            input_message_content=InputTextMessageContent(
                "<blockquote><b>🌸 Use inline search to find waifus!</b></blockquote>",
                parse_mode=enums.ParseMode.HTML,
            ),
        )
    ]


@app.on_inline_query()
async def inline_handler(client: Client, query: InlineQuery):
    raw     = query.query.strip()
    offset  = int(query.offset) if query.offset else 0
    results = []

    try:
        if raw.startswith("col."):
            parts      = raw.split(" ", 1)
            uid_part   = parts[0][4:]
            search_str = parts[1].lower() if len(parts) > 1 else ""

            if not uid_part.lstrip("-").isdigit():
                return await query.answer(_empty_result(), cache_time=5)

            user_id    = int(uid_part)
            page       = await _get_user_page(user_id, search_str, offset)
            next_offset    = str(offset + len(page)) if len(page) == RESULTS_PER_PAGE else ""

            try:
                user       = await client.get_users(user_id)
                owner_name = user.first_name
            except Exception:
                owner_name = "User"

            for w in page:
                if not w.get("img_url"):
                    continue
                count   = w.get("count", 1)
                caption = _build_collection_caption(w, owner_name, count)
                results.append(
                    _photo_result(
                        w["img_url"],
                        caption=caption,
                        parse_mode=enums.ParseMode.HTML,
                        title=w.get("name", "?"),
                        description=f"{w.get('rarity', '')} · {w.get('anime_name', w.get('anime', 'Unknown'))} · ×{count}",
                    )
                )

        elif raw:
            waifus      = await _search_global(raw)
            page        = waifus[offset: offset + RESULTS_PER_PAGE]
            next_offset = str(offset + len(page)) if len(page) == RESULTS_PER_PAGE else ""

            for w in page:
                if not w.get("img_url"):
                    continue
                caption = _build_global_caption(w)
                results.append(
                    _photo_result(
                        w["img_url"],
                        caption=caption,
                        parse_mode=enums.ParseMode.HTML,
                        title=w.get("name", "?"),
                        description=f"{RARITY_EMOJI.get(w.get('rarity',''), '◈')} {w.get('rarity', '')} · {w.get('anime_name', w.get('anime', 'Unknown'))}",
                    )
                )

        else:
            waifus      = await _get_all_global()
            page        = waifus[offset: offset + RESULTS_PER_PAGE]
            next_offset = str(offset + len(page)) if len(page) == RESULTS_PER_PAGE else ""

            for w in page:
                if not w.get("img_url"):
                    continue
                caption = _build_global_caption(w)
                results.append(
                    _photo_result(
                        w["img_url"],
                        caption=caption,
                        parse_mode=enums.ParseMode.HTML,
                        title=w.get("name", "?"),
                        description=f"{RARITY_EMOJI.get(w.get('rarity',''), '◈')} {w.get('rarity', '')}",
                    )
                )

        if not results and offset == 0:
            results = _empty_result()
            next_offset = ""

        await query.answer(
            results,
            cache_time=5,
            next_offset=next_offset,
            is_personal=raw.startswith("col."),
        )

    except Exception:
        await query.answer(_empty_result(), cache_time=5)
            
