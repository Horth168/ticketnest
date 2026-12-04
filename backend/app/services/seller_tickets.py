"""Getting the ticket from the seller after it sells.

Sellers hide their QR code when they list, so the full ticket is collected once a buyer has paid:
the seller is told by email and the TicketNest bot, then uploads it on the website (My listings) or
asks the admins in the TicketNest Support group. That group is shared, so tickets and order numbers must
never be posted there. Files are private: only that seller and staff can open them.
"""
from __future__ import annotations

from datetime import timedelta
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Order, OrderStatus, SellerTicket, TelegramUser, TicketType, User
from app.services import notify
from app.services import telegram as tg
from app.services.settings_store import get_setting
from app.utils import as_aware, fmt_usd2, percent_of, utcnow

TO_DELIVER = (OrderStatus.paid, OrderStatus.preparing, OrderStatus.awaiting_delivery)
MAX_FILES = 10
e = tg.e


def upload_url() -> str:
    return f"{settings.SITE_URL.rstrip('/')}/account/listings"


def support_name(db: Session) -> str:
    return get_setting(db, "telegram")["delivery_username"]


def chat_url(db: Session) -> str:
    name = support_name(db)
    text = quote("Hi admin, my ticket sold on TicketNest and I need help.")
    return f"https://t.me/{name}?text={text}" if name else ""


def seller_of(order: Order) -> User | None:
    it = order.items[0]
    return it.listing.seller if it.listing else None


def net_cents(order: Order) -> int:
    it = order.items[0]
    return (it.unit_price_cents - percent_of(it.unit_price_cents, order.commission_bps)) * it.quantity


def is_e_ticket(order: Order) -> bool:
    return order.items[0].listing.ticket_type == TicketType.e_ticket


def ask(db: Session, order: Order, *, reminder: bool = False) -> None:
    """Telegram message to the seller (only arrives if they linked Telegram and started the bot)."""
    seller = seller_of(order)
    if not seller:
        return
    it = order.items[0]
    if not reminder:
        order.seller_asked_at, order.seller_reminders = utcnow(), 0
    url, chat = upload_url(), chat_url(db)
    buttons = ([[{"text": "📤 Upload my ticket", "url": url}]] if url.startswith("https://") and is_e_ticket(order) else []) \
        + ([[{"text": "💬 Ask an admin", "url": chat}]] if chat else [])
    what = ("Please upload the full ticket with the QR code visible on our website, so we can send it to the buyer. "
            "Never post your ticket in a Telegram group." if is_e_ticket(order)
            else "Please ask an admin in our support group to arrange the transfer.")
    head = "⏰ <b>We still need your ticket</b>" if reminder else "🎉 <b>Your ticket is sold and the buyer has paid</b>"
    notify.to_user(db, seller, f"{head}\nOrder: <b>{e(order.order_number)}</b>\n{e(it.concert_title)}\n"
                               f"{e(it.category_name)} × {it.quantity}\nYou earn: <b>{fmt_usd2(net_cents(order))}</b>, "
                               f"paid after the concert\n\n{what}", kind="seller_ticket", buttons=buttons or None)


def reach(db: Session, seller: User) -> list[str]:
    """How an alert can get to this seller."""
    out = ["email"] if seller.email else []
    row = db.query(TelegramUser).filter_by(telegram_id=seller.telegram_id).first() if seller.telegram_id else None
    if row and row.can_message and get_setting(db, "telegram").get("customer_updates", True):
        out.append("telegram")
    return out


def received(db: Session, order: Order, count: int) -> None:
    seller = seller_of(order)
    tg.queue_admin(db, f"📥 <b>TICKET RECEIVED FROM SELLER</b>\nOrder: <b>{e(order.order_number)}</b>\n"
                       f"{e(order.items[0].concert_title)}\nSeller: {e(seller.full_name if seller else '-')}\n"
                       f"New files: {count}\n\nCheck it, then send it to the buyer."
                   + notify._admin_link(f"/orders/{order.id}"), kind="seller_ticket_received")


def remind_due(db: Session) -> int:
    """Background job: remind a seller who has not uploaded after 12 hours, tell the admins after 24.
    When the concert is less than 2 days away this happens after 1 and 3 hours."""
    from app.services import email as mail
    now = utcnow()
    rows = (db.query(Order).filter(Order.status.in_(TO_DELIVER), Order.seller_asked_at.isnot(None),
                                   Order.seller_reminders < 2, Order.seller_asked_at <= now - timedelta(hours=1))
            .order_by(Order.seller_asked_at).limit(200).all())
    mails, n = [], 0
    for o in rows:
        starts = as_aware(o.items[0].concert_starts_at)
        seller = seller_of(o)
        if not seller or o.seller_tickets or starts <= now or not is_e_ticket(o):
            continue
        first, second = (1, 3) if starts - now < timedelta(hours=48) else (12, 24)
        waited = now - as_aware(o.seller_asked_at)
        if o.seller_reminders == 0 and waited >= timedelta(hours=first):
            ask(db, o, reminder=True)
            mails.append(o)
            o.seller_reminders = 1
        elif o.seller_reminders == 1 and waited >= timedelta(hours=second):
            it = o.items[0]
            name = it.listing.contact_telegram
            tg.queue_admin(db, f"⏰ <b>SELLER HAS NOT SENT THE TICKET</b>\nOrder: <b>{e(o.order_number)}</b>\n"
                               f"{e(it.concert_title)}\nShow: {e(it.show_text)}\nSeller: {e(seller.full_name)}"
                               f"{' · @' + e(name) if name else ''}\nPhone: {e(it.listing.contact_phone or '-')}\n\n"
                               "They were asked and reminded. Call or message them, or refund the buyer."
                           + notify._admin_link(f"/orders/{o.id}"), kind="seller_ticket_late")
            o.seller_reminders = 2
        else:
            continue
        n += 1
    if n:
        db.commit()
    for o in mails:
        mail.send_ticket_sold(o, reminder=True)
    return n


def sale_out(db: Session, order: Order) -> dict:
    """What the seller sees about a sale. Never includes the buyer's details."""
    it = order.items[0]
    return {"order_number": order.order_number, "status": order.status.value, "concert_title": it.concert_title,
            "category": it.category_name, "seat_info": it.seat_info, "quantity": it.quantity, "show": it.show_text,
            "listing_id": it.listing_id, "earnings_cents": net_cents(order), "e_ticket": is_e_ticket(order),
            "can_upload": order.status in TO_DELIVER, "chat_url": chat_url(db), "support": support_name(db),
            "files": files_out(order)}


def files_out(order: Order) -> list[dict]:
    from app.utils import iso
    return [{"id": f.id, "name": f.original_name, "type": f.content_type, "at": iso(f.created_at)}
            for f in order.seller_tickets]
