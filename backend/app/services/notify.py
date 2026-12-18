"""Business notifications: admin alerts to the Telegram admin group, and order updates to customers
who opened the TicketNest bot (Telegram only lets a bot message people who pressed Start).

These are only messages. Pressing a button in Telegram goes back through routers/telegram.py, which
checks the presser's Telegram ID against TELEGRAM_ADMIN_ID before anything changes.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Order, TicketListing, User, WithdrawalRequest
from app.services import telegram as tg
from app.services.settings_store import get_setting
from app.utils import contact_label, fmt_local, fmt_usd2, telegram_link, utcnow

e = tg.e


def _site(db: Session) -> str:
    return get_setting(db, "site")["name"].upper()


def _admin_link(path: str) -> str:
    base = settings.SITE_URL.rstrip("/")
    return f'\n<a href="{e(base)}/admin{path}">Open in admin</a>' if base.startswith("https://") else ""


def _listing_line(listing: TicketListing) -> str:
    return (f"Concert: {e(listing.concert.title)}\nCategory: {e(listing.category.name)}\n"
            f"Quantity: {listing.quantity}\nListing Price: {fmt_usd2(listing.price_cents)} each")


# ---------------------------------------------------------------- admin alerts
def new_registration(db: Session, user: User, method: str) -> None:
    who = user.email or (f"@{user.telegram_username}" if user.telegram_username else f"Telegram {user.telegram_id}")
    tg.queue_admin(db, f"👤 <b>{_site(db)} — NEW CUSTOMER</b>\nName: {e(user.full_name)}\nAccount: {e(who)}\n"
                       f"Signed up with: {e(method)}", kind="registration")


def listing_buttons(listing_id: int) -> list[list[dict]]:
    return [[{"text": "✅ Approve", "callback_data": f"lst:ok:{listing_id}"},
             {"text": "❌ Reject", "callback_data": f"lst:no:{listing_id}"}],
            [{"text": "📎 Proof & receipt", "callback_data": f"lst:files:{listing_id}"},
             {"text": "👤 Seller & payout QR", "callback_data": f"lst:seller:{listing_id}"}]]


def new_listing(db: Session, listing: TicketListing, *, edited: bool = False, old_price: int | None = None) -> None:
    """A listing waits for review: a new one, or one its seller edited (old_price: the price before the edit)."""
    head = "✏️ <b>{} — EDITED LISTING</b>" if edited else "🎫 <b>{} — NEW LISTING</b>"
    price = (f"Price change: {fmt_usd2(old_price)} → <b>{fmt_usd2(listing.price_cents)}</b>\n"
             if edited and old_price is not None and old_price != listing.price_cents else "")
    seller = listing.seller.full_name if listing.seller else "TicketNest"
    text = (f"{head.format(_site(db))}\nListing: #{listing.id}\nSeller: {e(seller)}\n{_listing_line(listing)}\n{price}"
            f"Original price: {fmt_usd2(listing.original_price_cents)}\nSeat: {e(listing.seat_info or '-')}\n"
            f"Proof files: {len(listing.files)}\nStatus: <b>Pending Approval</b>"
            + (f"\n🆕 <b>New category requested by the seller: {e(listing.category.name)}</b>\n"
               "Approving this listing adds it to the concert for everyone." if listing.category.is_proposed else "")
            + _duplicate_line(db, listing)
            + _admin_link(f"/listings/{listing.id}"))
    tg.queue_admin(db, text, kind="listing_new", buttons=listing_buttons(listing.id))


def _duplicate_line(db: Session, listing: TicketListing) -> str:
    from app.services.listings import find_duplicate
    dup = find_duplicate(db, seller_id=listing.seller_id, concert_id=listing.concert_id,
                         category_id=listing.category_id, show_at=listing.show_at, seat_info=listing.seat_info,
                         exclude_id=listing.id)
    if not dup:
        return ""
    return (f"\n⚠️ <b>Possible duplicate of listing #{dup.id}</b> (same seller, category and seat, "
            f"{fmt_usd2(dup.price_cents)}). The seller says it is a different ticket: check the proof before approving.")


def listing_lowered(db: Session, listing: TicketListing, old_price: int, old_qty: int) -> None:
    parts = []
    if listing.price_cents != old_price:
        parts.append(f"Price: {fmt_usd2(old_price)} → <b>{fmt_usd2(listing.price_cents)}</b>")
    if listing.quantity != old_qty:
        parts.append(f"Quantity: {old_qty} → <b>{listing.quantity}</b>")
    tg.queue_admin(db, f"💸 <b>{_site(db)} — LISTING UPDATED</b>\nListing: #{listing.id}\n{_listing_line(listing)}\n"
                       + "\n".join(parts) + "\nStill on sale (a lower price or fewer tickets needs no new review)."
                       + _admin_link(f"/listings/{listing.id}"), kind="listing_price")


def listing_reviewed(db: Session, listing: TicketListing, approved: bool, by: str) -> None:
    head = "✅ LISTING APPROVED" if approved else "❌ LISTING REJECTED"
    reason = f"\nReason: {e(listing.rejection_reason)}" if not approved and listing.rejection_reason else ""
    tg.queue_admin(db, f"<b>{_site(db)} — {head}</b>\nListing: #{listing.id}\n{_listing_line(listing)}\nBy: {e(by)}{reason}",
                   kind="listing_reviewed")
    if listing.seller:
        msg = (f"✅ Your listing #{listing.id} for <b>{e(listing.concert.title)}</b> ({e(listing.category.name)}) "
               "is approved and now on sale." if approved else
               f"Your listing #{listing.id} for <b>{e(listing.concert.title)}</b> was not approved.{reason}")
        to_user(db, listing.seller, msg, kind="listing_reviewed")


def order_buttons(order_id: int) -> list[list[dict]]:
    return [[{"text": "🧾 View order", "callback_data": f"ord:view:{order_id}"},
             {"text": "👤 Customer", "callback_data": f"ord:cust:{order_id}"},
             {"text": "💳 Payment", "callback_data": f"ord:pay:{order_id}"}]]


def _order_block(db: Session, order: Order) -> str:
    it = order.items[0]
    return (f"Order: <b>{e(order.order_number)}</b>\nConcert: {e(it.concert_title)}\nShow: <b>{e(it.show_text)}</b>\nTicket Category: {e(it.category_name)}\n"
            f"Quantity: {it.quantity}\nSeller Listing Price: {fmt_usd2(it.unit_price_cents)}"
            f"{' each' if it.quantity > 1 else ''}\nBuyer Payment: {fmt_usd2(order.total_cents)}")


def new_purchase(db: Session, order: Order) -> None:
    tg.queue_admin(db, f"🛒 <b>{_site(db)} — NEW PURCHASE</b>\n{_order_block(db, order)}\nPayment Status: AWAITING KHQR\n"
                       f"Customer: {e(order.contact_name)}\nChannel: {e(order.channel)}\n"
                       f"Order Time: {fmt_local(order.created_at or utcnow())}", kind="order_new")


def payment_verified(db: Session, order: Order, source: str) -> None:
    pay = order.payments[-1] if order.payments else None
    tg.queue_admin(db, f"✅ <b>{_site(db)} — NEW ORDER</b>\n{_order_block(db, order)}\nPayment Status: <b>VERIFIED</b> "
                       f"({e(source)})\nPayment Ref: {e(pay.reference if pay else '')}\n"
                       f"Customer: {e(order.contact_name)}\nTelegram: {e(contact_label(order.contact_telegram, order.contact_phone))}\n"
                       f"Order Time: {fmt_local(order.created_at)}\n\nNext: contact the buyer on Telegram and send the ticket."
                   + _admin_link(f"/orders/{order.id}"), kind="payment_verified", buttons=order_buttons(order.id)
                   + [[{"text": "📦 Mark delivered", "callback_data": f"ord:deliver:{order.id}"}]])


def payment_failed(db: Session, order: Order, reason: str) -> None:
    tg.queue_admin(db, f"⚠️ <b>{_site(db)} — PAYMENT FAILED</b>\nOrder: {e(order.order_number)}\n{e(reason)}",
                   kind="payment_failed", buttons=order_buttons(order.id))


def payment_expired(db: Session, order: Order) -> None:
    tg.queue_admin(db, f"⌛ <b>{_site(db)} — PAYMENT EXPIRED</b>\nOrder: {e(order.order_number)} · {fmt_usd2(order.total_cents)}\n"
                       f"Customer: {e(order.contact_name)}\nTickets went back on sale.", kind="payment_expired")


def payment_unmatched(db: Session, text: str, buttons: list[list[dict]] | None = None) -> None:
    tg.queue_admin(db, text, kind="payment_unmatched", buttons=buttons)


def withdrawal_requested(db: Session, w: WithdrawalRequest) -> None:
    tg.queue_admin(db, f"💸 <b>{_site(db)} — WITHDRAWAL REQUEST</b>\nRequest: #{w.id}\nSeller: {e(w.user.full_name)}\n"
                       f"Amount: <b>{fmt_usd2(w.amount_cents)}</b>\nTo: {e(w.method)} · {e(w.account_name)} · "
                       f"<code>{e(w.account_number)}</code>\nPay it from your bank app, then mark it paid."
                   + _admin_link("/withdrawals"), kind="withdrawal_new",
                   buttons=[[{"text": "💳 Payout QR", "callback_data": f"wd:qr:{w.id}"},
                             {"text": "✅ Mark as paid", "callback_data": f"wd:paid:{w.id}"}]])


def withdrawal_completed(db: Session, w: WithdrawalRequest, by: str) -> None:
    tg.queue_admin(db, f"✅ <b>{_site(db)} — WITHDRAWAL COMPLETED</b>\nRequest: #{w.id} · {fmt_usd2(w.amount_cents)}\n"
                       f"Seller: {e(w.user.full_name)}\nBy: {e(by)}", kind="withdrawal_done")
    to_user(db, w.user, f"💸 Your withdrawal #{w.id} of <b>{fmt_usd2(w.amount_cents)}</b> has been paid to "
                        f"{e(w.method)} {e(w.account_number)}.", kind="withdrawal_done")


def low_stock(db: Session, listing: TicketListing) -> None:
    threshold = int(get_setting(db, "inventory")["low_stock_threshold"])
    if 0 < listing.available <= threshold:
        key = f"low:{listing.id}:{listing.available}"
        if key in db.info.setdefault("tn_alerted", set()):
            return
        db.info["tn_alerted"].add(key)
        tg.queue_admin(db, f"📉 <b>{_site(db)} — LOW STOCK</b>\n{e(listing.concert.title)} · {e(listing.category.name)}\n"
                           f"Listing #{listing.id}: {listing.available} ticket(s) left", kind="low_stock")


def sold_out(db: Session, listing: TicketListing) -> None:
    tg.queue_admin(db, f"🔥 <b>{_site(db)} — SOLD OUT</b>\n{e(listing.concert.title)} · {e(listing.category.name)}\n"
                       f"Listing #{listing.id} has no tickets left.", kind="sold_out")
    if listing.seller:
        to_user(db, listing.seller, f"🔥 All tickets in your listing #{listing.id} ({e(listing.concert.title)}) are sold.",
                kind="sold_out")


# ---------------------------------------------------------------- customer messages
def to_user(db: Session, user: User | None, text: str, *, kind: str, buttons=None) -> None:
    """DM a customer through the bot, only if they turned on alerts or linked Telegram, and pressed Start."""
    from app.services import tg_alerts
    if not user or not get_setting(db, "telegram").get("customer_updates", True):
        return
    chat = tg_alerts.chat_of(db, user)
    if chat:
        tg.queue(db, chat, text, kind=f"customer_{kind}", buttons=buttons)


def _support_button(db: Session) -> list[list[dict]] | None:
    from app.services import support
    name = support.contact(db)
    return [[{"text": "💬 TicketNest Support", "url": f"https://t.me/{name}"}]] if name else None


def customer_order_update(db: Session, order: Order, kind: str) -> None:
    it = order.items[0]
    texts = {
        "paid": (f"✅ <b>Payment confirmed</b> · {e(order.order_number)}\n{e(it.concert_title)} · {e(it.category_name)} × {it.quantity}\n📅 {e(it.show_text)}\n\n"
                 "Our team will contact you through Telegram to deliver your ticket."),
        "delivered": f"🎫 <b>Ticket delivered</b> · {e(order.order_number)}\nEnjoy the show! Your order history has the details.",
        "cancelled": f"Your order {e(order.order_number)} was cancelled. {e(order.cancel_reason)}",
        "refunded": f"💸 Your order {e(order.order_number)} was refunded. {e(order.cancel_reason)}",
        "expired": f"⌛ The payment time for {e(order.order_number)} ran out, so the tickets were released. You can check out again.",
        "issue_resolved": (f"✅ We checked your report on {e(order.order_number)}: {e(order.issue_resolution)}\n"
                           "Message us if you still need help."),
    }
    if kind in texts:
        to_user(db, order.buyer, texts[kind], kind=f"order_{kind}", buttons=_support_button(db) if kind == "paid" else None)


# ---------------------------------------------------------------- "notify me"
ALERT_GAP_HOURS = 6   # at most one alert per fan per concert in this window


def concert_alerts(db: Session, listing: TicketListing) -> int:
    """A listing just went on sale: tell everyone who tapped 'Notify me' for the concert
    (Telegram DM if they linked the bot, plus email). Returns how many fans were notified."""
    from datetime import timedelta

    from app.models import ConcertAlert
    from app.services import email as mail
    from app.services.pricing import buyer_unit_price
    from app.utils import as_aware
    c = listing.concert
    if not c.is_published or c.is_demo or listing.available <= 0:
        return 0
    now = utcnow()
    price = fmt_usd2(buyer_unit_price(db, listing.price_cents))
    url = f"{settings.SITE_URL.rstrip('/')}/concerts/{c.slug}"
    n = 0
    told: set[int] = set()
    for a in db.query(ConcertAlert).filter_by(concert_id=c.id).all():
        if a.last_notified_at and as_aware(a.last_notified_at) > now - timedelta(hours=ALERT_GAP_HOURS):
            continue
        if listing.seller_id and a.user_id == listing.seller_id:
            continue
        u = a.user
        if not u or not u.is_active:
            continue
        btn = [[{"text": "🎫 See tickets", "url": url}]] if url.startswith("https://") else None
        to_user(db, u, f"🔔 <b>Tickets on sale</b>\n{e(c.title)}\n{e(listing.category.name)} · {price} each · "
                       f"{listing.available} left", kind="concert_alert", buttons=btn)
        if u.email:
            mail.send_concert_alert(u.email, u.full_name, listing, price)
        a.last_notified_at = now
        told.add(a.user_id)
        n += 1
    # fans who follow the artist (and did not get the message above)
    from app.models import ArtistFollow
    for f in db.query(ArtistFollow).filter_by(artist_id=c.artist_id).all():
        if f.user_id in told or (listing.seller_id and f.user_id == listing.seller_id):
            continue
        if f.last_notified_at and as_aware(f.last_notified_at) > now - timedelta(hours=ALERT_GAP_HOURS):
            continue
        u = f.user
        if not u or not u.is_active:
            continue
        btn = [[{"text": "🎫 See tickets", "url": url}]] if url.startswith("https://") else None
        to_user(db, u, f"🔔 <b>New {e(c.artist.name)} tickets</b>\n{e(c.title)}\n{e(listing.category.name)} · {price} each · "
                       f"{listing.available} left", kind="artist_alert", buttons=btn)
        if u.email:
            mail.send_concert_alert(u.email, u.full_name, listing, price, follow=c.artist.name)
        f.last_notified_at = now
        n += 1
    return n


def followers_new_concert(db: Session, c) -> int:
    """A concert was published for the first time: tell everyone who follows the artist (once per concert)."""
    from app.models import ArtistFollow
    from app.services import email as mail
    if not c.is_published or c.is_demo or c.fans_notified_at is not None or c.last_at < utcnow():
        return 0
    c.fans_notified_at = utcnow()
    url = f"{settings.SITE_URL.rstrip('/')}/concerts/{c.slug}"
    btn = [[{"text": "🎫 See the concert", "url": url}]] if url.startswith("https://") else None
    n = 0
    for f in db.query(ArtistFollow).filter_by(artist_id=c.artist_id).all():
        u = f.user
        if not u or not u.is_active:
            continue
        to_user(db, u, f"🆕 <b>New {e(c.artist.name)} concert</b>\n{e(c.title)}\n📅 {e(fmt_local(c.starts_at, '%a %d %b %Y'))}"
                       f" · {e(c.city)}\n\nTickets from fans appear on TicketNest as soon as they are checked.",
                kind="artist_concert", buttons=btn)
        if u.email:
            mail.send_artist_concert(u.email, u.full_name, c)
        n += 1
    return n


# ---------------------------------------------------------------- buyer protection
def order_issue(db: Session, order: Order) -> None:
    from app.services.orders import REPORT_REASONS, buyer_history
    it = order.items[0]
    h = buyer_history(db, order.buyer_id, exclude_order_id=order.id)
    flag = " ⚠️" if h["reports"] or h["refunds"] else ""
    seller = it.listing.seller.full_name if it.listing and it.listing.seller else "TicketNest stock"
    tg.queue_admin(db, f"🚩 <b>{_site(db)} — BUYER REPORTED A PROBLEM</b>\nOrder: <b>{e(order.order_number)}</b>\n"
                       f"{e(it.concert_title)} · {e(it.category_name)} × {it.quantity}\n"
                       f"Reason: <b>{e(REPORT_REASONS.get(order.issue_reason, order.issue_reason))}</b>\n"
                       f"“{e(order.issue_details[:600])}”\nBuyer: {e(order.contact_name)} · "
                       f"{e(contact_label(order.contact_telegram, order.contact_phone))}\n\n"
                       f"Seller: {e(seller)} · listing #{it.listing_id}\n"
                       f"Delivered: {fmt_local(order.delivered_at) if order.delivered_at else 'not yet'}"
                       f"{' · buyer confirmed receipt ' + fmt_local(order.buyer_confirmed_at) if order.buyer_confirmed_at else ''}\n"
                       f"Buyer history: {h['orders']} other order(s), {h['reports']} earlier report(s), "
                       f"{h['refunds']} refund(s){flag}\n"
                       f"Photos: {len(order.issue_evidence or [])}\n"
                       f"Concert: {e(it.show_text)}\n\n"
                       "⚠️ The seller's payout is frozen. Contact the buyer, check with the seller, then "
                       "dismiss the report or refund the buyer in the admin dashboard."
                   + _admin_link(f"/orders/{order.id}"), kind="order_issue",
                   buttons=([[{"text": "💬 Message buyer", "url": telegram_link(order.contact_telegram, order.contact_phone)}]]
                            if telegram_link(order.contact_telegram, order.contact_phone) else []) + order_buttons(order.id))


def buyer_confirmed(db: Session, order: Order) -> None:
    tg.queue_admin(db, f"👍 <b>{_site(db)} — BUYER CONFIRMED RECEIPT</b>\nOrder: {e(order.order_number)} · "
                       f"{e(order.items[0].concert_title)}", kind="buyer_confirmed")


def seller_payout_released(db: Session, order: Order) -> None:
    from app.models import User
    from app.services.wallet import _sellers
    for seller_id, amount in _sellers(order).items():
        to_user(db, db.get(User, seller_id), f"💰 Your earnings of <b>{fmt_usd2(amount)}</b> for {e(order.order_number)} "
                                              "are now available. You can request a withdrawal from your wallet.",
                kind="payout_released")


def send_issue_evidence(order_number: str, keys: list[str]) -> None:
    """Background: post the buyer's report photos into the admin group (after the report is saved)."""
    import threading

    from app.services import storage

    def run():
        for target in tg.admin_targets():
            for i, k in enumerate(keys, 1):
                try:
                    data = storage.read_private(k)
                    kind = storage.sniff(data) or "image/jpeg"
                    tg.send_file(target, data, f"{order_number}-report-{i}" + {"image/png": ".png", "image/webp": ".webp"}.get(kind, ".jpg"),
                                 kind, f"📷 Report photo {i}/{len(keys)} · {order_number}")
                except Exception:  # noqa: BLE001
                    pass
    if keys and tg.enabled() and tg.SYNC_FOR_TESTS is None:
        threading.Thread(target=run, daemon=True).start()
