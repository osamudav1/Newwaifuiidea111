from __future__ import annotations

import html
import re
import secrets
from typing import Dict

from pyrogram import Client, StopPropagation, enums, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

import config
from YUKIWAFUS import app
from YUKIWAFUS.utils.access import admin_ids
from YUKIWAFUS.modules.WAIFU.balance import add_coins, fmt

# A short-lived in-memory state is sufficient here: the receipt itself is sent
# directly to Telegram and never stored in the bot process.
pending_deposits: Dict[int, int] = {}
processed_deposits: set[str] = set()

# Only users in the middle of a deposit reach the handlers below, so they do not
# swallow every other private command or photo.
_depositing = filters.create(
    lambda _, __, m: bool(m.from_user and m.from_user.id in pending_deposits)
)


def _deposit_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("💵 ငွေဖြည့်ရန်", callback_data="deposit_start")]]
    )


def _deposit_intro(user_id: int) -> str:
    return (
        "💵 <b>ငွေဖြည့်ရန်</b>\n\n"
        "ငွေဖြည့်လိုပါက အောက်ပါခလုတ်ကို နှိပ်ပါ။\n"
        "သင့်တောင်းခံချက်ကို Owner/Admin ဆီ ပို့ပြီး စစ်ဆေးပေးပါမည်။\n\n"
        f"🆔 Your ID: <code>{user_id}</code>\n"
        "ငွေဖြည့်ပြီးနောက် Owner/Admin က သင့် balance ထဲသို့ ထည့်ပေးပါမည်။"
    )


def _amount_text() -> str:
    return (
        "💵 <b>ငွေဖြည့်ရန်</b>\n\n"
        "ထည့်လိုသော ပမာဏကို <b>$</b> ဖြင့် ရိုက်ပို့ပါ။\n"
        "ဥပမာ — <code>10</code>\n\n"
        "ပယ်ဖျက်လိုပါက <code>/cancel</code> ကို ရိုက်ပို့ပါ။"
    )


def _proof_text(amount: int) -> str:
    return (
        f"✅ ပမာဏ <b>${amount:,}</b> ကို လက်ခံရရှိပါပြီ။\n\n"
        "ငွေလွှဲပြေစာ၏ screenshot သို့မဟုတ် ဓာတ်ပုံကို ယခုပို့ပေးပါ။\n"
        "စစ်ဆေးပြီးနောက် Owner/Admin က သင့် balance ထဲသို့ ထည့်ပေးပါမည်။"
    )


@app.on_message(filters.command("deposit", prefixes=["/", "+"]))
async def deposit_cmd(client: Client, message: Message):
    pending_deposits.pop(message.from_user.id, None)
    await message.reply_text(
        _deposit_intro(message.from_user.id),
        parse_mode=enums.ParseMode.HTML,
        reply_markup=_deposit_menu(),
    )


@app.on_callback_query(filters.regex("^deposit_start$"))
async def deposit_start_callback(client: Client, callback_query):
    user_id = callback_query.from_user.id
    try:
        # The rest of the flow happens in DM, even if the button was in a group.
        await client.send_message(user_id, _amount_text(), parse_mode=enums.ParseMode.HTML)
    except Exception:
        return await callback_query.answer(
            "Bot ကို DM မှာ /start အရင်နှိပ်ပြီး ထပ်ကြိုးစားပါ။", show_alert=True
        )
    pending_deposits[user_id] = 0  # waiting for the amount
    if callback_query.message.chat.id == user_id:
        await callback_query.answer()
    else:
        await callback_query.answer("DM မှာ ဆက်လုပ်ပါ။", show_alert=True)


@app.on_message(filters.command("cancel", prefixes=["/", "+"]) & _depositing)
async def deposit_cancel(client: Client, message: Message):
    if pending_deposits.pop(message.from_user.id, None) is not None:
        await message.reply_text("❌ ငွေဖြည့်တောင်းခံမှုကို ပယ်ဖျက်လိုက်ပါပြီ။")


@app.on_message(
    filters.private & filters.text & _depositing & ~filters.regex(r"^[/+]")
)
async def deposit_amount(client: Client, message: Message):
    user_id = message.from_user.id
    raw = message.text.replace("$", "").replace(",", "").strip()
    if not re.fullmatch(r"[1-9]\d*", raw):
        return await message.reply_text(
            "⚠️ ပမာဏမမှန်ပါ။ $ ဖြင့် အပေါင်းကိန်းဂဏန်းတစ်ခုကိုသာ ရိုက်ပို့ပါ။\n"
            "ဥပမာ — <code>10</code>",
            parse_mode=enums.ParseMode.HTML,
        )

    amount = int(raw)
    if amount > 10_000_000:
        return await message.reply_text("⚠️ ပမာဏအများဆုံးမှာ $10,000,000 ဖြစ်ပါသည်။")

    pending_deposits[user_id] = amount
    await message.reply_text(_proof_text(amount), parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.private & filters.photo & _depositing, group=-2)
async def deposit_receipt(client: Client, message: Message):
    user_id = message.from_user.id
    if not pending_deposits.get(user_id):
        await message.reply_text("⚠️ ပမာဏကို အရင်ရိုက်ပို့ပါ။ ပယ်ဖျက်ရန် /cancel")
        raise StopPropagation
    amount = pending_deposits.pop(user_id)
    user = message.from_user
    name = html.escape(user.first_name or "User")
    caption = (
        "💵 <b>ငွေဖြည့်တောင်းခံမှုအသစ်</b>\n\n"
        f"👤 အသုံးပြုသူ: <a href=\"tg://user?id={user.id}\">{name}</a>\n"
        f"🆔 User ID: <code>{user.id}</code>\n"
        f"💰 ပမာဏ: <b>${amount:,}</b>\n\n"
        "ပြေစာကို စစ်ဆေးပြီး Approve သို့မဟုတ် Reject ကိုနှိပ်ပါ။"
    )
    request_id = secrets.token_hex(6)
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Approve", callback_data=f"deposit_approve:{request_id}:{user.id}:{amount}"),
        InlineKeyboardButton("❌ Reject", callback_data=f"deposit_reject:{request_id}:{user.id}:{amount}"),
    ]])

    delivered = 0
    for owner_id in admin_ids():
        try:
            await client.send_photo(
                owner_id,
                message.photo.file_id,
                caption=caption,
                parse_mode=enums.ParseMode.HTML,
                reply_markup=keyboard,
            )
            delivered += 1
        except Exception:
            continue

    if delivered:
        await message.reply_text(
            "✅ ပြေစာကို Owner/Admin ဆီ ပို့ပြီးပါပြီ။\n"
            "စစ်ဆေးပြီးနောက် သင့် balance ထဲသို့ ငွေဖြည့်ပေးပါမည်။"
        )
    else:
        await message.reply_text(
            "⚠️ Owner/Admin ကို မပို့နိုင်သေးပါ။ ခဏအကြာတွင် +deposit ဖြင့် ထပ်မံကြိုးစားပါ။"
        )
    raise StopPropagation


@app.on_callback_query(filters.regex(r"^deposit_(approve|reject):([a-f0-9]+):(\d+):(\d+)$"))
async def deposit_decision(client: Client, callback_query):
    if callback_query.from_user.id not in admin_ids():
        return await callback_query.answer("Owner/Admin သာ ဆုံးဖြတ်နိုင်ပါသည်။", show_alert=True)

    match = re.match(r"^deposit_(approve|reject):([a-f0-9]+):(\d+):(\d+)$", callback_query.data)
    decision, request_id, user_id, amount = match.group(1), match.group(2), int(match.group(3)), int(match.group(4))
    deposit_key = request_id
    if deposit_key in processed_deposits:
        return await callback_query.answer("ဤတောင်းခံမှုကို ဆုံးဖြတ်ပြီးသားဖြစ်ပါသည်။", show_alert=True)
    processed_deposits.add(deposit_key)
    if decision == "approve":
        new_balance = await add_coins(user_id, amount)
        result = f"✅ ${amount:,} ကို balance ထဲ ထည့်ပြီးပါပြီ။ လက်ကျန်: {fmt(new_balance)}"
        try:
            await client.send_message(
                user_id,
                f"✅ <b>ငွေဖြည့်ခြင်း အတည်ပြုပြီးပါပြီ။</b>\n\n"
                f"ထည့်ပေးသည့်ပမာဏ: <b>${amount:,}</b>\n"
                f"လက်ကျန်: {fmt(new_balance)}",
                parse_mode=enums.ParseMode.HTML,
            )
        except Exception:
            pass
    else:
        result = f"❌ ${amount:,} ငွေဖြည့်တောင်းခံမှုကို ပယ်ချလိုက်ပါပြီ။"
        try:
            await client.send_message(user_id, "❌ ငွေဖြည့်တောင်းခံမှုကို ပယ်ချလိုက်ပါသည်။ ပြေစာမှန်ကန်မှုကို စစ်ဆေးပြီး ထပ်မံတင်ပြပါ။")
        except Exception:
            pass

    await callback_query.answer(re.sub(r"<[^>]+>", "", result), show_alert=True)
    await callback_query.message.edit_reply_markup(None)
    await callback_query.message.reply_text(result, parse_mode=enums.ParseMode.HTML)
