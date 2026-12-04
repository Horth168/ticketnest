"""Private support: customers write to the TicketNest bot, the admin group gets the message, and an admin
answers by replying to it there. Customers never see each other or the admins' own accounts.

Each forwarded message ends with "#c<chat id>", which is how a reply finds its way back.
"""
from __future__ import annotations

import re
import time

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Order, OrderItem, OrderStatus, User
from app.services import social
from app.services import telegram as tg
from app.services.settings_store import get_setting

e = tg.e
TAG = re.compile(r"#c(\d{3,16})\s*$")
WITH_CAPTION = ("photo", "document", "video", "voice", "audio", "animation")
MAX_MESSAGES, WINDOW = 20, 600
_recent: dict[int, list[float]] = {}


def contact(db: Session) -> str:
    """Where people write to us privately: the bot, or the saved username if there is no bot."""
    bot = social.telegram_bot_username() if tg.admin_targets() else ""
    return bot or get_setting(db, "telegram")["delivery_username"]


def page(db: Session) -> str:
    """Where the website's Support buttons go: the support group, whose pinned message explains how to
    write to the bot. Emails and bot messages link straight to the bot (contact)."""
    return get_setting(db, "telegram")["support_username"] or contact(db)


def _who(db: Session, frm: dict) -> str:
    tid = int(frm["id"])
    name = e(" ".join(filter(None, (frm.get("first_name"), frm.get("last_name")))) or "Customer")
    line = f"<b>{name}</b>" + (f" @{e(frm['username'])}" if frm.get("username") else "")
    user = db.query(User).filter(or_(User.telegram_id == tid, User.alert_chat_id == tid)).first()
    if user:
        paid = Order.status.notin_([OrderStatus.awaiting_payment, OrderStatus.cancelled])
        bought = db.query(Order.order_number).filter(Order.buyer_id == user.id, paid).order_by(Order.id.desc()).first()
        sold = (db.query(Order.order_number).join(OrderItem).filter(OrderItem.seller_id == user.id, paid)
                .order_by(Order.id.desc()).first())
        line += f"\nAccount: {e(user.full_name)}" + (f" · bought {bought[0]}" if bought else "") + (f" · sold {sold[0]}" if sold else "")
    return line


def from_customer(db: Session, msg: dict) -> None:
    frm, cid = msg.get("from") or {}, int(msg["chat"]["id"])
    if frm.get("is_bot"):
        return
    now = time.time()
    if len(_recent) > 2000:
        _recent.clear()
    last = _recent.get(cid, [])
    recent = [t for t in last if now - t < WINDOW]
    if len(recent) >= MAX_MESSAGES:
        return
    _recent[cid] = recent + [now]
    text = msg.get("text") or ""
    if not text and not any(k in msg for k in WITH_CAPTION):
        tg.send_now(cid, "Please send a text message, a photo or a file.")
        return
    head, tail = f"💬 <b>SUPPORT</b>\n{_who(db, frm)}\n\n", f"\n\n↩️ Reply to this message to answer privately\n#c{cid}"
    ok = False
    for target in tg.admin_targets():
        if text:
            res = tg.send_now(target, head + e(text[:3000]) + tail)
        else:
            res = tg.call("copyMessage", chat_id=target, from_chat_id=cid, message_id=msg["message_id"],
                          caption=head + e((msg.get("caption") or "")[:500]) + tail, parse_mode="HTML")
        ok = ok or bool(res and res.get("ok"))
    if not ok:
        tg.send_now(cid, "Sorry, your message could not be sent. Please try again in a few minutes.")
    elif not recent:
        tg.send_now(cid, "✅ We got your message. Our team will answer you here. This chat is private.")


def from_admin(msg: dict) -> bool:
    """An admin replied to a forwarded support message: send the reply to that customer. True if it was one."""
    original = msg.get("reply_to_message") or {}
    chat = str(msg["chat"]["id"])
    bot_id = settings.TELEGRAM_BOT_TOKEN.split(":", 1)[0]
    if chat not in tg.admin_targets() or str((original.get("from") or {}).get("id")) != bot_id:
        return False
    m = TAG.search(original.get("text") or original.get("caption") or "")
    if not m:
        return False
    res = tg.call("copyMessage", chat_id=int(m[1]), from_chat_id=chat, message_id=msg["message_id"])
    if res and res.get("ok"):
        tg.call("setMessageReaction", chat_id=chat, message_id=msg["message_id"], reaction=[{"type": "emoji", "emoji": "👍"}])
    else:
        tg.send_now(chat, "⚠️ Not delivered. This customer may have blocked the bot.")
    return True
