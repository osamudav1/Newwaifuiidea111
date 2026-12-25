"""Drive every command and button through the loaded handlers, offline.

Telegram and MongoDB are faked. Calls are checked against Pyrogram's real method
signatures and updates are dispatched like Pyrogram does (one handler per group).

    pip install -r requirements.txt mongomock-motor
    python tests/test_handlers.py
"""

import asyncio
import importlib
import inspect
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

OWNER, ALICE, BOB, GROUP = 1, 111, 222, -1001234567890
os.environ.update(
    API_ID="1", API_HASH="x", BOT_TOKEN="1:x", MONGO_DB_URI="mongodb://fake",
    OWNER_ID=str(OWNER), SUDO_USERS="", SUPPORT_CHAT="", UPDATE_CHANNEL="",
    LOG_CHANNEL="", AUTHORIZED_GROUPS="", AUTHORIZED_GROUP_ID="", WAIFU_API_URL="unset",
)

import motor.motor_asyncio
from mongomock_motor import AsyncMongoMockClient

motor.motor_asyncio.AsyncIOMotorClient = lambda *a, **k: AsyncMongoMockClient()

from pyrogram import Client, StopPropagation, enums, types
from pyrogram.handlers import CallbackQueryHandler, InlineQueryHandler, MessageHandler

calls: list = []      # (method, kwargs) sent to "Telegram"
errors: list = []


def user(uid):
    return types.User(id=uid, first_name=f"U{uid}", is_bot=False, client=bot)


class FakeBot:
    """Accepts only methods and arguments that pyrogram.Client really has."""

    me = types.User(id=999, first_name="Bot", username="testbot", is_bot=True)
    username = "testbot"
    parser = None
    parse_mode = enums.ParseMode.DEFAULT
    executor = None
    loop = None
    _ids = 1000

    def __getattr__(self, name):
        real = getattr(Client, name)

        async def call(*args, **kwargs):
            bound = inspect.signature(real).bind(self, *args, **kwargs).arguments
            calls.append((name, dict(bound)))
            if name == "get_me":
                return self.me
            if name == "get_users":
                return user(bound["user_ids"])
            if name == "get_chat_member":
                return types.ChatMember(status=enums.ChatMemberStatus.OWNER)
            FakeBot._ids += 1
            chat_id = bound.get("chat_id", ALICE)
            return message(None, ALICE, chat_id, mid=FakeBot._ids, photo="photo" in name)

        return call

    async def get_chat_photos(self, chat_id, limit=0):
        return
        yield


bot = FakeBot()
FakeBot.me = types.User(id=999, first_name="Bot", username="testbot", is_bot=True, client=bot)


def message(text, uid, chat_id, *, mid=1, photo=False, reply_to=None):
    kind = enums.ChatType.PRIVATE if chat_id > 0 else enums.ChatType.SUPERGROUP
    return types.Message(
        id=mid, client=bot, from_user=user(uid), date=datetime.now(),
        chat=types.Chat(id=chat_id, type=kind, title="G"),
        text=types.messages_and_media.message.Str(text).init(None) if text else None,
        photo=types.Photo(file_id="FILEID", file_unique_id="u", width=1, height=1,
                          file_size=1, date=datetime.now()) if photo else None,
        reply_to_message=reply_to,
    )


async def dispatch(update):
    """Same rules as Dispatcher.handler_worker. Returns names of callbacks run."""
    wanted = {types.Message: MessageHandler, types.CallbackQuery: CallbackQueryHandler,
              types.InlineQuery: InlineQueryHandler}[type(update)]
    ran = []
    for group in app.dispatcher.groups.values():
        for handler in group:
            if not isinstance(handler, wanted) or not await handler.check(bot, update):
                continue
            ran.append(handler.callback.__name__)
            try:
                await handler.callback(bot, update)
            except StopPropagation:
                return ran
            except Exception as exc:
                errors.append(f"{handler.callback.__name__}: {type(exc).__name__}: {exc}")
            break
    return ran


async def say(text, uid=ALICE, chat_id=ALICE, **kw):
    calls.clear()
    return await dispatch(message(text, uid, chat_id, **kw))


async def press(data, uid=ALICE, chat_id=ALICE, photo=True):
    calls.clear()
    query = types.CallbackQuery(
        id="1", client=bot, from_user=user(uid), chat_instance="1", data=data,
        message=message(None, 999, chat_id, photo=photo),
    )
    return await dispatch(query)


def sent(method):
    return [kw for name, kw in calls if name == method]


async def fake_telegram_post(method, payload, files=None):
    calls.append((method, {**payload, "files": files}))
    body = payload.get("caption") or payload.get("text") or ""
    buttons = [b for row in payload.get("reply_markup", {}).get("inline_keyboard", []) for b in row]
    if "<emoji" in body or "<spoiler" in body or any(
        not (b.get("url") or b.get("callback_data") or b.get("copy_text")) for b in buttons
    ):
        errors.append(f"Bot API would reject {method}: {buttons or body[:60]}")
    return {"ok": True, "result": {"message_id": 5}}


def _commands_of(flt) -> set:
    """Command names a (possibly combined) Pyrogram filter listens for."""
    if flt is None:
        return set()
    found = set(getattr(flt, "commands", ()))
    for part in ("base", "other"):
        found |= _commands_of(getattr(flt, part, None))
    return found


async def main():
    global app
    bot.loop = asyncio.get_running_loop()
    import config
    from YUKIWAFUS import app
    from YUKIWAFUS.modules import ALL_MODULES
    from YUKIWAFUS.utils import botapi

    botapi._post = fake_telegram_post
    for module in ALL_MODULES:
        importlib.import_module("YUKIWAFUS.modules." + module)
    await asyncio.sleep(0.1)  # handlers are registered asynchronously

    from YUKIWAFUS.database import Mangodb as db
    from YUKIWAFUS.modules.WAIFU import deposit, inline_query, spawn

    await db.waifudb.insert_one({"waifu_id": 1, "name": "Rem", "rarity": "Rare",
                                 "anime_name": "A", "event": "Standard",
                                 "img_url": "https://example.com/r.jpg"})

    # /hclaim works from /addwaifu cards when no API is configured
    await say("/hclaim")
    assert (await db.collectiondb.find_one({"user_id": ALICE}))["waifus"][0]["name"] == "Rem"

    # every command answers, in DM and in a group
    commands = ("start help balance profile me harem hmode daily fav battlestats title shop "
                "mytitles rank top level search check ping deposit botstats guess "
                "unequip equip buytitle pay gift trade battle").split()
    for chat_id in (ALICE, GROUP):
        for command in commands:
            if command == "battle" and chat_id == ALICE:
                continue
            ran = await say(f"/{command}", chat_id=chat_id)
            assert ran and calls, f"/{command} in {chat_id}: no reply ({ran})"
    for command in "setwelcome welcome addwaifu edit gban stats chatlog sudolist logger userpic".split():
        assert await say(f"/{command}", OWNER, OWNER) and calls, f"owner /{command}: no reply"

    # /balance shows the caller's profile photo, or the default without one
    await say("/balance")
    assert sent("send_photo")[0]["photo"] == config.WAIFU_PICS[0]

    async def one_photo(chat_id, limit=0):
        yield types.Photo(file_id=f"AVATAR{chat_id}", file_unique_id="a", width=1,
                          height=1, file_size=1, date=datetime.now())

    bot.get_chat_photos = one_photo
    await say("/balance", chat_id=GROUP, reply_to=message("hi", BOB, GROUP))
    assert sent("send_photo")[0]["photo"] == f"AVATAR{ALICE}"
    del bot.get_chat_photos

    # only the owner sees the admin help button
    for uid, visible in ((ALICE, False), (OWNER, True)):
        for act in (lambda: say("/help", uid, uid), lambda: press("waifu_help", uid, uid)):
            await act()
            markup = next(kw for name, kw in calls if name in ("sendPhoto", "editMessageCaption"))
            datas = [b.get("callback_data") for row in markup["reply_markup"]["inline_keyboard"] for b in row]
            assert ("help_cat admin" in datas) is visible, (uid, datas)
    await press("help_cat admin")
    assert not sent("editMessageCaption")

    # /help uploads the bundled picture
    from YUKIWAFUS.utils import botapi

    await say("/help")
    upload = sent("sendPhoto")[0]["files"]["photo"]
    assert upload.endswith("help.jpg") and os.path.getsize(upload) > 0
    botapi._form({"chat_id": 1, "reply_markup": {"inline_keyboard": []}}, {"photo": upload})

    # the Menu button lists admin commands only for the owner
    from YUKIWAFUS.utils.menu import set_command_menus

    calls.clear()
    await set_command_menus(bot)
    menus = {type(kw["scope"]).__name__: [c.command for c in kw["commands"]]
             for kw in sent("set_bot_commands")}
    handled = {c for group in app.dispatcher.groups.values() for h in group
               for c in _commands_of(h.filters)}
    for scope, names in menus.items():
        assert len(names) <= 100 and len(names) == len(set(names))
        assert set(names) <= handled, set(names) - handled
        assert ("addsudo" in names) is (scope == "BotCommandScopeChat"), scope
    assert not {"addwaifu", "broadcast", "spawnon"} & set(menus["BotCommandScopeDefault"])

    # /shop uses the /setwelcome picture, or the default if it cannot be sent
    await db.titlesdb.insert_one(
        {"type": "catalog", "title_id": "t1", "name": "T", "price": 1})
    await db.onoffdb.insert_one({"key": "welcome_photo", "value": "WELCOME"})
    await say("/shop")
    assert sent("send_photo")[0]["photo"] == "WELCOME"
    await db.onoffdb.delete_many({"key": "welcome_photo"})
    await say("/shop")
    assert sent("send_photo")[0]["photo"] == config.WAIFU_PICS[0]

    # /ccgift: owner only, to whoever the owner replies to (themself included)
    async def card_count(uid, card_id):
        doc = await db.collectiondb.find_one({"user_id": uid}) or {}
        return [c["waifu_id"] for c in doc.get("waifus", [])].count(card_id)

    for target in (BOB, OWNER):
        had = await card_count(target, 1)
        await say("/ccgift 1", OWNER, GROUP, reply_to=message("hi", target, GROUP))
        assert await card_count(target, 1) == had + 1, (calls, errors)
        await say("/ccgift 999", OWNER, GROUP, reply_to=message("hi", target, GROUP))
        assert calls and await card_count(target, 999) == 0
    had = await card_count(ALICE, 1)
    assert "ccgift_cmd" not in await say("/ccgift 1", ALICE, GROUP,
                                         reply_to=message("hi", ALICE, GROUP))
    assert await card_count(ALICE, 1) == had
    for uid, card in ((BOB, 1), (OWNER, 1)):
        await db.collectiondb.update_one({"user_id": uid}, {"$pull": {"waifus": {"waifu_id": card}}})

    # /cinfo and its Delete Harem button: owner only, with a confirmation
    bob_msg = message("hi", BOB, GROUP)
    assert "cinfo_cmd" not in await say("/cinfo", ALICE, GROUP, reply_to=bob_msg)
    await say("/cinfo", OWNER, GROUP, reply_to=bob_msg)
    info = sent("send_message")[0]
    assert "Harem" in info["text"] and str(BOB) in info["text"], (calls, errors)
    ask = info["reply_markup"].inline_keyboard[0][0].callback_data

    async def waifus(uid):
        doc = await db.collectiondb.find_one({"user_id": uid}) or {}
        return len(doc.get("waifus", []))

    async def ask_and_get(data_or_command, is_command=False):
        if is_command:
            await say(data_or_command, OWNER, OWNER)
        else:
            await press(data_or_command, OWNER, GROUP)
        return [b.callback_data for b in sent("send_message")[0]["reply_markup"].inline_keyboard[0]]

    await db.collectiondb.update_one(
        {"user_id": BOB}, {"$push": {"waifus": {"waifu_id": 1, "name": "Rem"}}})
    had, others = await waifus(BOB), await waifus(ALICE)
    assert had
    yes, no = await ask_and_get(ask)
    await press(yes, ALICE, GROUP)
    await press(no, OWNER, GROUP)
    await press(yes, OWNER, GROUP)  # used up by "no"
    assert await waifus(BOB) == had
    yes, _ = await ask_and_get(ask)
    await press(yes, OWNER, GROUP)
    assert await waifus(BOB) == 0 and await waifus(ALICE) == others

    # /api all delete removes every card after sending a backup, IDs restart at 1
    from YUKIWAFUS.modules.ADMIN.addwaifu import _next_waifu_id

    coins = (await db.balancedb.find_one({"user_id": ALICE}))["coins"]
    await db.collectiondb.update_one(
        {"user_id": OWNER}, {"$push": {"waifus": {"waifu_id": 1}}}, upsert=True)
    saved = (await db.waifudb.find({}, {"_id": 0}).to_list(None),
             await db.collectiondb.find({}, {"_id": 0}).to_list(None))
    yes, _ = await ask_and_get("/api all delete", True)
    assert await db.waifudb.count_documents({}) == len(saved[0]) > 0, saved[0]
    await press(yes, OWNER, OWNER)
    assert sent("send_document")[0]["chat_id"] == OWNER, (calls, errors)
    assert await db.waifudb.count_documents({}) == 0 and await _next_waifu_id() == 1
    assert not any([await waifus(u) for u in (ALICE, BOB, OWNER)])
    assert (await db.balancedb.find_one({"user_id": ALICE}))["coins"] == coins
    await db.waifudb.insert_many(saved[0])  # restore for the checks below
    await db.collectiondb.delete_many({})
    await db.collectiondb.insert_many(saved[1])

    # deposit: button -> amount -> receipt -> approve
    await press("deposit_start")
    assert deposit.pending_deposits[ALICE] == 0
    await say("10")
    assert deposit.pending_deposits[ALICE] == 10
    await say(None, photo=True)
    receipt = sent("send_photo")[0]
    assert receipt["chat_id"] == OWNER, "receipt must reach the owner"
    approve = receipt["reply_markup"].inline_keyboard[0][0].callback_data
    before = (await db.balancedb.find_one({"user_id": ALICE}))["coins"]
    await press(approve, OWNER, OWNER)
    assert (await db.balancedb.find_one({"user_id": ALICE}))["coins"] == before + 10

    # every fixed button has a handler
    await press("help_cat waifu")
    assert sent("editMessageCaption"), "help category on a photo must edit the caption"
    for data in ("my_harem_inline", "waifu_help", "back_to_start_home", "help_close",
                 "bal_top", "rank:coins",
                 "rank:guessers", "rank:waifus", "rank:groups", f"hmode:{ALICE}",
                 f"set_rarity:{ALICE}:Rare", f"harem:0:{ALICE}:None", f"xp_top:{GROUP}"):
        for chat_id in (ALICE, GROUP):
            assert await press(data, chat_id=chat_id) and calls, f"button {data}: nothing"
    await say("/start help")
    assert any("ʜᴇʟᴘ" in str(kw.get("caption", "")) for kw in sent("sendPhoto"))

    # gift and trade move cards without duplicating them
    async def cards(uid):
        doc = await db.collectiondb.find_one({"user_id": uid}) or {}
        return [c["waifu_id"] for c in doc.get("waifus", [])]

    bob_msg = message("hi", BOB, GROUP)
    await say("/gift 1", chat_id=GROUP, reply_to=bob_msg)
    await press(f"gift_confirm:{ALICE}:{BOB}:1", chat_id=GROUP)
    assert await cards(ALICE) == [] and await cards(BOB) == [1], (
        "gift", await cards(ALICE), await cards(BOB), calls, errors)

    await db.collectiondb.update_one(
        {"user_id": ALICE}, {"$push": {"waifus": {"waifu_id": 2, "name": "Ram"}}})
    await say("/trade 2 1", chat_id=GROUP, reply_to=bob_msg)
    trade = sent("send_photo")[0]["reply_markup"].inline_keyboard[0][0].callback_data
    await press(trade, ALICE, GROUP)
    await press(trade, BOB, GROUP)
    assert await cards(ALICE) == [1] and await cards(BOB) == [2], "trade duplicated cards"

    # spawn -> guess
    spawn.active_spawns[GROUP] = {"waifu_id": 3, "name": "Emilia", "img_url": "FILEID"}
    await say("/guess Emilia", BOB, GROUP)
    assert await cards(BOB) == [2, 3]

    # /w and .w on the spawned card
    spawn.active_spawns[GROUP] = {"waifu_id": 86, "name": "Mitsuri Kanroji",
                                  "rarity": "Rare", "img_url": "FILEID", "message_id": 77}
    for command in ("/w", ".w"):
        await say(command, BOB, GROUP, reply_to=message(None, 999, GROUP, mid=77, photo=True))
        reply = sent("sendMessage")[0]
        assert "Mitsuri Kanroji" in reply["text"] and "<b>ID :</b> 86" in reply["text"], reply
        copies = [b["copy_text"]["text"] for b in reply["reply_markup"]["inline_keyboard"][0]]
        assert copies == ["/guess Mitsuri", "/guess Mitsuri Kanroji"], copies
    await say(".w", BOB, GROUP, reply_to=message(None, 999, GROUP, mid=78))
    assert "Mitsuri" not in sent("sendMessage")[0]["text"]
    spawn.active_spawns.pop(GROUP)

    # anti auto-bot: 5 fast catches in a row ban; a slow one restarts the count
    from YUKIWAFUS.modules.WAIFU import guess

    async def catch(uid, seconds):
        guess.cooldowns.clear()
        guess.guessed_chats.clear()  # normally done by spawn_waifu
        spawn._blocked_users.clear()  # the chat spam limit is not under test
        spawn._user_timestamps.clear()
        spawn.active_spawns[GROUP] = {
            "waifu_id": 3, "name": "Emilia", "img_url": "FILEID", "message_id": 77,
            "added_by": "x", "spawned_at": datetime.now() - timedelta(seconds=seconds)}
        await say("/guess Emilia", uid, GROUP, mid=500)

    carol = 333
    for seconds in (1, 2, 3, 1, 20, 1, 1, 1, 1):
        await catch(carol, seconds)
    assert not await db.gbansdb.find_one({"user_id": carol})
    await catch(carol, 2)
    ban = await db.gbansdb.find_one({"user_id": carol})
    assert ban and ban["duration_days"] == 7, ban
    notices = {kw["chat_id"]: kw["text"] for kw in sent("send_message")}
    assert "AUTO BAN" in notices[GROUP] and "Reason" in notices[GROUP], notices
    assert str(GROUP) in notices[OWNER] and "https://t.me/c/1234567890/" in notices[OWNER], notices
    stored = (await db.collectiondb.find_one({"user_id": carol}))["waifus"][0]
    assert not {"added_by", "message_id", "spawned_at"} & set(stored), stored
    assert "guess_handler" not in await say("/guess x", carol, GROUP), "banned user not blocked"
    for _ in range(6):
        await catch(OWNER, 1)
    assert not await db.gbansdb.find_one({"user_id": OWNER})

    await db.ensure_indexes()
    assert "waifus.waifu_id_1" in await db.collectiondb.index_information()

    # inline search, including a card stored as a Telegram file_id
    await db.waifudb.insert_one({"waifu_id": 4, "name": "File", "img_url": "AgACAgFILE"})
    for text in ("", "Fil", f"col.{BOB}"):
        calls.clear()
        await dispatch(types.InlineQuery(id="1", client=bot, from_user=user(ALICE),
                                         query=text, offset="", chat_type=enums.ChatType.PRIVATE))
        results = sent("answer_inline_query")[0]["results"]
        assert any(type(r).__name__.startswith("InlineQueryResult") and
                   type(r).__name__ != "InlineQueryResultArticle" for r in results), text

    assert not errors, "\n".join(errors)
    print("OK", flush=True)


if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())
    os._exit(0)  # auto-delete timers are still sleeping
