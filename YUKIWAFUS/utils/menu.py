"""The commands Telegram lists under the "Menu" button, per kind of user."""

from pyrogram import types

import config
from YUKIWAFUS.Logging import LOGGER

# Usable by everyone, in DM and in groups.
USER = [
    ("start", "Bot ကို စတင်ရန်"),
    ("help", "အကူအညီ menu"),
    ("hclaim", "နေ့စဉ် waifu နဲ့ coin ယူရန်"),
    ("guess", "ပေါ်လာတဲ့ waifu ကို ခန့်မှန်းရန်"),
    ("harem", "ကိုယ့် waifu collection"),
    ("hmode", "harem ကို rarity နဲ့ စစ်ရန်"),
    ("fav", "waifu ကို favourite ထားရန်"),
    ("search", "waifu ရှာရန်"),
    ("check", "waifu အချက်အလက် ကြည့်ရန်"),
    ("profile", "ကိုယ့် profile card"),
    ("balance", "coin လက်ကျန်"),
    ("deposit", "ငွေဖြည့်ရန်"),
    ("cancel", "လုပ်လက်စကို ပယ်ဖျက်ရန်"),
    ("pay", "reply ထောက်ပြီး coin ပို့ရန်"),
    ("gift", "reply ထောက်ပြီး waifu လက်ဆောင်ပေးရန်"),
    ("trade", "reply ထောက်ပြီး waifu လဲရန်"),
    ("shop", "title ဆိုင်"),
    ("buytitle", "title ဝယ်ရန်"),
    ("mytitles", "ကိုယ့် title များ"),
    ("equip", "title တပ်ရန်"),
    ("unequip", "title ဖြုတ်ရန်"),
    ("rank", "အဆင့်ဇယား"),
    ("level", "level နဲ့ XP"),
    ("battlestats", "battle မှတ်တမ်း"),
    ("botstats", "bot စာရင်းအင်း"),
    ("ping", "bot အခြေအနေ စစ်ရန်"),
]

# Only work inside a group.
GROUP_ONLY = [
    ("w", "card ကို reply ထောက်ပြီး နာမည်ကြည့်ရန်"),
    ("battle", "reply ထောက်ပြီး battle ခေါ်ရန်"),
    ("ctop", "ထိပ်တန်း group များ"),
]

# The bot requires Telegram group admin for these.
GROUP_ADMIN = [
    ("spawnon", "waifu spawn ဖွင့်ရန်"),
    ("spawnoff", "waifu spawn ပိတ်ရန်"),
    ("xpon", "XP ဖွင့်ရန်"),
    ("xpoff", "XP ပိတ်ရန်"),
]

# Bot sudo users and the owner.
SUDO = [
    ("addwaifu", "waifu card အသစ်ထည့်ရန်"),
    ("broadcast", "user အားလုံးဆီ စာပို့ရန်"),
    ("stats", "bot စာရင်းအင်း အပြည့်"),
    ("chatlog", "group chat log"),
    ("logger", "log ဖွင့်/ပိတ်"),
    ("userpic", "profile ပုံ ဖွင့်/ပိတ်"),
    ("fspawn", "waifu ကို ချက်ချင်း spawn ရန်"),
    ("setspawn", "message ဘယ်နှစ်ခုမှာ spawn မလဲ"),
    ("addcoins", "coin ထည့်ပေးရန်"),
    ("deduct", "coin နှုတ်ရန်"),
    ("addtitle", "title ထည့်ရန်"),
    ("deltitle", "title ဖျက်ရန်"),
    ("listtitles", "title စာရင်း"),
    ("setwelcome", "welcome ပုံ သတ်မှတ်ရန်"),
    ("welcome", "welcome ကြိုကြည့်ရန်"),
    ("delwelcome", "welcome ဖျက်ရန်"),
    ("resetwelcome", "welcome မူလအတိုင်း ပြန်ထားရန်"),
    ("sudolist", "sudo user စာရင်း"),
]

OWNER = [
    ("addsudo", "sudo user ထည့်ရန်"),
    ("rmsudo", "sudo user ဖြုတ်ရန်"),
    ("ccgift", "reply ထောက်ပြီး card ပေးရန် (card id)"),
    ("cinfo", "reply ထောက်ပြီး user အချက်အလက် ကြည့်ရန်"),
    ("api", "all delete = card အားလုံး ဖျက်ရန်"),
    ("gban", "user ကို global ban"),
    ("ungban", "global ban ဖြုတ်ရန်"),
    ("edit", "waifu card ပြင်ရန်"),
    ("backupcards", "card များ backup လုပ်ရန်"),
    ("backupstatus", "backup အခြေအနေ"),
    ("backupstop", "backup ရပ်ရန်"),
    ("setbackupchannel", "backup channel သတ်မှတ်ရန်"),
    ("setgamegroup", "ဒီ group မှာ bot သုံးခွင့်ပေးရန်"),
    ("removegamegroup", "ဒီ group မှာ bot သုံးခွင့်ပိတ်ရန်"),
]


def _commands(pairs: list) -> list:
    return [types.BotCommand(command, description) for command, description in pairs]


async def set_admin_menu(client, user_id: int) -> None:
    """Show a sudo user (or the owner) their extra commands in their DM."""
    pairs = USER + GROUP_ONLY + GROUP_ADMIN + SUDO
    if user_id == config.OWNER_ID:
        pairs = pairs + OWNER
    try:
        await client.set_bot_commands(_commands(pairs), scope=types.BotCommandScopeChat(user_id))
    except Exception as exc:  # e.g. they have never opened the bot
        LOGGER.warning("Admin command menu not set for one user: %s", exc)


async def remove_admin_menu(client, user_id: int) -> None:
    try:
        await client.delete_bot_commands(scope=types.BotCommandScopeChat(user_id))
    except Exception as exc:
        LOGGER.warning("Admin command menu not removed: %s", exc)


async def set_command_menus(client) -> None:
    group = USER + GROUP_ONLY
    for pairs, scope in (
        (USER, types.BotCommandScopeDefault()),
        (USER, types.BotCommandScopeAllPrivateChats()),
        (group, types.BotCommandScopeAllGroupChats()),
        (group + GROUP_ADMIN, types.BotCommandScopeAllChatAdministrators()),
    ):
        try:
            await client.set_bot_commands(_commands(pairs), scope=scope)
        except Exception as exc:
            LOGGER.warning("Command menu not set: %s", exc)
    for user_id in dict.fromkeys([config.OWNER_ID, *config.SUDO_USERS]):
        if user_id:
            await set_admin_menu(client, user_id)
