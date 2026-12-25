"""Copy cards from the old per-user ``waifus`` array into ``user_cards``.

The old array is left in place as a backup. ``cards_moved`` records how many of
its entries have been copied, so running this again never counts a card twice.
"""

from YUKIWAFUS.Logging import LOGGER
from YUKIWAFUS.database.Mangodb import collectiondb, usercardsdb
from YUKIWAFUS.utils.cards import card_key, card_snapshot


async def _move(doc: dict) -> tuple[int, bool]:
    """Copy one user's not-yet-copied cards. Returns (cards, verified)."""
    user_id = doc["user_id"]
    done = doc.get("cards_moved")
    new = [card for card in doc.get("waifus", [])[done or 0:] if card]
    total = len(doc["waifus"])

    rows: dict[str, dict] = {}
    for card in new:
        row = rows.setdefault(card_key(card), {"count": 0, "got_at": 0})
        row.update(card_snapshot(card))
        row["count"] += 1
        row["got_at"] = max(row["got_at"], card.get("timestamp") or 0)

    if done is None:
        # First copy: exact values, so an interrupted run is simply repeated.
        for key, row in rows.items():
            await usercardsdb.update_one(
                {"user_id": user_id, "card": key}, {"$set": row}, upsert=True
            )
        saved = await usercardsdb.find({"user_id": user_id}).to_list(None)
        if sum(row["count"] for row in saved) != len(new):
            return len(new), False
        await collectiondb.update_one(
            {"_id": doc["_id"]}, {"$set": {"cards_moved": total, "card_total": len(new)}}
        )
    else:
        # Cards an old bot instance added while the new one was starting.
        claim = await collectiondb.update_one(
            {"_id": doc["_id"], "cards_moved": done}, {"$set": {"cards_moved": total}}
        )
        if not claim.modified_count:
            return 0, True
        await collectiondb.update_one({"_id": doc["_id"]}, {"$inc": {"card_total": len(new)}})
        for key, row in rows.items():
            count = row.pop("count")
            await usercardsdb.update_one(
                {"user_id": user_id, "card": key},
                {"$set": row, "$inc": {"count": count}},
                upsert=True,
            )
    return len(new), True


async def migrate_cards() -> dict:
    """Move everything still pending. Returns totals for the owner's report."""
    report = {"users": 0, "cards": 0, "failed": []}
    async for doc in collectiondb.find({"waifus.0": {"$exists": True}}):
        if len(doc["waifus"]) <= (doc.get("cards_moved") or 0):
            continue
        try:
            cards, verified = await _move(doc)
        except Exception as exc:
            LOGGER.exception("Card migration failed for one user: %s", exc)
            cards, verified = 0, False
        if verified:
            report["users"] += 1
            report["cards"] += cards
        else:
            report["failed"].append(doc.get("user_id"))
    if report["users"] or report["failed"]:
        LOGGER.info(
            "Card migration: %d users, %d cards, %d failed",
            report["users"], report["cards"], len(report["failed"]),
        )
    return report
