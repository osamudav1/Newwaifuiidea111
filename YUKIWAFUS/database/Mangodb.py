from motor.motor_asyncio import AsyncIOMotorClient
from config import MONGO_DB_URI

from YUKIWAFUS.Logging import LOGGER

if not MONGO_DB_URI:
    raise RuntimeError(
        "MongoDB URI is missing. Set MONGO_DB_URI (or MONGO_URL) "
        "in the environment before starting the bot."
    )

LOGGER.info("Connecting to MongoDB...")
try:
    _mongo_ = AsyncIOMotorClient(
        MONGO_DB_URI,
        serverSelectionTimeoutMS=10_000,
    )
    mongodb = _mongo_.YUKIWAFUS
    LOGGER.info("MongoDB client initialized ✓")
except Exception as e:
    raise RuntimeError(f"MongoDB connection failed: {e}") from e

# ── Collections ───────────────────────────────────────────────────────────────

# Users & Chats
usersdb       = mongodb.users
chatsdb       = mongodb.chats
blockeddb     = mongodb.blocked_users
gbansdb       = mongodb.gbans
sudoersdb     = mongodb.sudoers

# Waifu Core
waifudb       = mongodb.waifus          # all waifu characters
collectiondb  = mongodb.user_collection # user waifu collections
haremdb       = mongodb.harem
usercardsdb   = mongodb.user_cards      # one row per (user, card) with a count
favdb         = mongodb.favourites

# Economy
balancedb     = mongodb.balance         # coins, tokens, sakura
shopdb        = mongodb.shop
tradedb       = mongodb.trades
giftdb        = mongodb.gifts

# Games
gamesdb       = mongodb.games           # game state per chat
chat_guessdb  = mongodb.chat_guess_stats # per-chat guess counts by user
game_statsdb  = mongodb.game_stats      # points, unlocks per user
leaderdb      = mongodb.leaderboard

# Flex
titlesdb      = mongodb.titles          # purchased titles
badgesdb      = mongodb.badges          # purchased badges
auradb        = mongodb.auras           # purchased auras

# Admin / Settings
onoffdb       = mongodb.onoff
backupdb      = mongodb.backup_state  # API card backup progress and deduplication
langdb        = mongodb.language
blacklistdb   = mongodb.blacklist_chats
authdb        = mongodb.auth_users
notesdb       = mongodb.notes
filtersdb     = mongodb.filters


# ── Indexes ───────────────────────────────────────────────────────────────────
# Not unique: older data may already hold duplicates.
_INDEXES = (
    (waifudb, "waifu_id"),
    (collectiondb, "user_id"),
    (collectiondb, "card_total"),
    (usercardsdb, [("user_id", 1), ("rarity", 1), ("name", 1)]),
    (usercardsdb, [("card", 1), ("count", -1)]),
    (usersdb, "user_id"),
    (chatsdb, "chat_id"),
    (gbansdb, "user_id"),
    (balancedb, "user_id"),
    (game_statsdb, "user_id"),
    (chat_guessdb, [("chat_id", 1), ("user_id", 1)]),
    (favdb, "user_id"),
)


async def ensure_indexes() -> None:
    """Make lookups stay fast as data grows. Safe to run on every start."""
    try:
        await usercardsdb.create_index([("user_id", 1), ("card", 1)], unique=True)
    except Exception as exc:
        LOGGER.warning("Unique card index not created: %s", exc)
    # The old card array is now only a backup; its indexes just take space.
    for name in ("waifus.waifu_id_1", "waifus.id_1", "waifus.name_1"):
        try:
            await collectiondb.drop_index(name)
        except Exception:
            pass
    for collection, keys in _INDEXES:
        try:
            await collection.create_index(keys)
        except Exception as exc:
            LOGGER.warning("Index on %s not created: %s", collection.name, exc)
