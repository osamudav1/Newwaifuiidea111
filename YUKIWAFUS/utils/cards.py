"""Helpers for the waifu cards stored in a user's collection."""

from YUKIWAFUS.database.Mangodb import collectiondb

_ID_FIELDS = ("waifu_id", "id", "_id")


def same_id(a, b) -> bool:
    """Card ids are stored as int or str depending on where they came from."""
    return a is not None and b is not None and str(a) == str(b)


async def remove_one_waifu(user_id: int, waifu_id) -> bool:
    """Remove exactly one copy of a card. False if the user no longer has it."""
    user = await collectiondb.find_one({"user_id": user_id})
    cards = (user or {}).get("waifus", [])
    for index, card in enumerate(cards):
        if any(field in card and str(card[field]) == str(waifu_id) for field in _ID_FIELDS):
            # Matching on the old list makes this a no-op if it changed meanwhile.
            result = await collectiondb.update_one(
                {"user_id": user_id, "waifus": cards},
                {"$set": {"waifus": cards[:index] + cards[index + 1:]}},
            )
            return bool(result.modified_count)
    return False
