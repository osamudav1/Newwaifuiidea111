"""Owned waifu cards: one document per (user, card) with a copy count.

``user_cards``      {user_id, card, count, got_at, waifu_id, name, rarity, ...}
``user_collection`` the user's profile; ``card_total`` is the sum of counts.
"""

import time

from YUKIWAFUS.database.Mangodb import collectiondb, usercardsdb

# Not part of a card itself: master-card bookkeeping, spawn state, ownership.
_UNUSED_FIELDS = (
    "_id", "added_by", "added_by_id", "date", "message_id", "chat_id", "spawned_at",
    "timestamp", "user_id", "card", "count", "got_at",
)


def same_id(a, b) -> bool:
    """Card ids are stored as int or str depending on where they came from."""
    return a is not None and b is not None and str(a) == str(b)


def card_key(card: dict) -> str:
    """The id a user's copies of this card are grouped under."""
    for field in ("card", "waifu_id", "id", "_id", "name"):
        if card.get(field) not in (None, ""):
            return str(card[field])
    return "unknown"


def card_snapshot(card: dict) -> dict:
    """The card fields worth keeping on a user's row."""
    slim = {k: v for k, v in card.items() if k not in _UNUSED_FIELDS and v not in (None, "")}
    if "character_name" in slim:
        slim.setdefault("name", slim.pop("character_name"))
    if "event" in slim:
        slim.pop("event_tag", None)
    return slim


async def add_card(user_id: int, username: str, first_name: str, card: dict) -> None:
    """Give a user one copy: a new row, or +1 on the row they already have."""
    await collectiondb.update_one(
        {"user_id": user_id},
        {
            "$set": {"username": username or "", "first_name": first_name},
            "$inc": {"card_total": 1},
        },
        upsert=True,
    )
    await usercardsdb.update_one(
        {"user_id": user_id, "card": card_key(card)},
        {"$set": {**card_snapshot(card), "got_at": time.time()}, "$inc": {"count": 1}},
        upsert=True,
    )


async def get_cards(user_id: int) -> list:
    """Every distinct card a user owns, each with its ``count``."""
    return await usercardsdb.find({"user_id": user_id}, {"_id": 0}).to_list(None)


async def get_card(user_id: int, card_id) -> dict | None:
    return await usercardsdb.find_one({"user_id": user_id, "card": str(card_id)}, {"_id": 0})


async def remove_one_waifu(user_id: int, waifu_id) -> bool:
    """Remove exactly one copy of a card. False if the user no longer has it."""
    key = {"user_id": user_id, "card": str(waifu_id)}
    # The count condition makes two quick calls unable to take the same copy.
    result = await usercardsdb.update_one({**key, "count": {"$gt": 0}}, {"$inc": {"count": -1}})
    if not result.modified_count:
        return False
    await usercardsdb.delete_one({**key, "count": {"$lte": 0}})
    await collectiondb.update_one({"user_id": user_id}, {"$inc": {"card_total": -1}})
    return True


async def clear_cards(user_id: int | None = None) -> None:
    """Delete one user's cards, or everyone's, including the pre-migration copy."""
    who = {} if user_id is None else {"user_id": user_id}
    await usercardsdb.delete_many(who)
    await collectiondb.update_many(
        who, {"$set": {"waifus": [], "favourites": [], "card_total": 0, "cards_moved": 0}}
    )
