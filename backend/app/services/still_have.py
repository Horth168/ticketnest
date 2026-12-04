"""Regularly ask sellers "Do you still have this ticket?", so tickets sold somewhere else don't stay on sale.

Every 3 days each seller with a ticket on sale is asked (bot and email). No answer within 2 days hides the
ticket (status "paused") until the seller says yes. Messages only go out in the daytime.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ListingStatus as S
from app.models import TicketListing, User
from app.services import audit, inventory, notify, seller_tickets
from app.services import telegram as tg
from app.utils import as_aware, fmt_local, local, utcnow

ASK_EVERY = timedelta(days=3)
ANSWER_WITHIN = timedelta(days=2)
DAYTIME = range(9, 20)      # Phnom Penh time
e = tg.e


def last_sure(l: TicketListing) -> datetime:
    """When we last knew the seller had the ticket: listed, reviewed, or confirmed."""
    return max(as_aware(d) for d in (l.created_at, l.reviewed_at, l.still_confirmed_at) if d)


def waiting(l: TicketListing) -> bool:
    """The seller was asked and has not answered yet."""
    return l.status in (S.available, S.paused) and bool(l.still_asked_at) and as_aware(l.still_asked_at) > last_sure(l)


def _message(db: Session, l: TicketListing, hidden: bool) -> None:
    head = ("🙈 <b>Your ticket is hidden</b>\nWe didn't hear from you, so buyers can't see it for now." if hidden
            else "🎫 <b>Do you still have this ticket?</b>")
    foot = "" if hidden else (f"\n\nPlease answer before {e(fmt_local(utcnow() + ANSWER_WITHIN, '%a %d %b, %H:%M'))}, "
                              "or it will be hidden from buyers.")
    notify.to_user(db, l.seller, f"{head}\n\n{e(l.concert.title)}\n{e(l.category.name)} × {l.available}"
                                 f"{' · ' + e(l.seat_info) if l.seat_info else ''}{foot}", kind="still_have",
                   buttons=[[{"text": "✅ Yes, put it back" if hidden else "✅ Yes, I have it", "callback_data": f"own:yes:{l.id}"}],
                            [{"text": "❌ Sold, remove it", "callback_data": f"own:no:{l.id}"}]])


def run(db: Session) -> int:
    """Background job."""
    now = utcnow()
    if local(now).hour not in DAYTIME:
        return 0
    asked: dict[int, list[TicketListing]] = {}
    hidden: dict[int, list[TicketListing]] = {}
    rows = (db.query(TicketListing).filter(TicketListing.status == S.available, TicketListing.seller_id.isnot(None),
                                           TicketListing.quantity_reserved == 0).order_by(TicketListing.id).all())
    for l in rows:
        if l.event_at <= now or l.concert.is_demo:
            continue
        if waiting(l):
            if now - as_aware(l.still_asked_at) < ANSWER_WITHIN:
                continue
            # only if nobody started paying for it in the meantime
            done = db.execute(update(TicketListing).where(TicketListing.id == l.id, TicketListing.status == S.available,
                                                          TicketListing.quantity_reserved == 0)
                              .values(status=S.paused).execution_options(synchronize_session=False))
            if done.rowcount == 1:
                db.refresh(l)
                audit.log(db, "listing.pause", "listing", l.id, label="system", data={"reason": "seller did not answer"})
                _message(db, l, True)
                hidden.setdefault(l.seller_id, []).append(l)
        elif now - last_sure(l) >= ASK_EVERY and seller_tickets.reach(db, l.seller):
            l.still_asked_at = now
            _message(db, l, False)
            asked.setdefault(l.seller_id, []).append(l)
    if hidden:
        lines = "\n".join(f"#{l.id} · {e(l.concert.title)} · {e(l.category.name)} · {e(l.seller.full_name)}"
                          for ls in hidden.values() for l in ls)
        tg.queue_admin(db, f"🙈 <b>TICKETS HIDDEN</b>\nThese sellers didn't confirm they still have the ticket:\n{lines[:3000]}",
                       kind="listing_paused")
    if asked or hidden:
        from app.services import email as mail
        db.commit()
        for group, is_hidden in ((asked, False), (hidden, True)):
            for ls in group.values():
                mail.send_still_have(ls, is_hidden)
    return len(asked) + len(hidden)


def answer(db: Session, l: TicketListing, have: bool, seller: User) -> None:
    if l.status not in (S.available, S.paused):
        raise HTTPException(400, "A buyer is paying for this ticket right now. If you no longer have it, message support now."
                            if l.status == S.reserved else "This listing is no longer on sale")
    if have:
        if l.event_at <= utcnow():
            raise HTTPException(400, "This concert has already started")
        l.still_confirmed_at = utcnow()
        if l.status == S.paused:
            l.status = S.available
            db.flush()
            inventory.refresh_status(db, l)
    else:
        # refuse if a buyer is checking out at this very moment
        done = db.execute(update(TicketListing).where(TicketListing.id == l.id, TicketListing.quantity_reserved == 0,
                                                      TicketListing.status.in_((S.available, S.paused)))
                          .values(status=S.cancelled).execution_options(synchronize_session=False))
        if done.rowcount != 1:
            raise HTTPException(400, "A buyer is paying for this ticket right now. If you no longer have it, message support now.")
        db.refresh(l)
    audit.log(db, "listing.still_have" if have else "listing.sold_elsewhere", "listing", l.id, actor=seller)


def button(db: Session, tid: int, action: str, listing_id: int) -> tuple[bool, str]:
    """A seller pressed a button under the bot's question. Returns (done, text to show)."""
    l = db.get(TicketListing, listing_id)
    if not l or not l.seller or not l.seller.is_active or tid not in (l.seller.telegram_id, l.seller.alert_chat_id) \
            or action not in ("yes", "no"):
        return False, "This button is not for your account."
    try:
        answer(db, l, action == "yes", l.seller)
    except HTTPException as ex:
        db.rollback()
        return False, str(ex.detail)
    db.commit()
    return True, ("Thank you! Your ticket is on sale." if action == "yes" else "Removed from sale. Thank you for telling us.")


def my_listings_url() -> str:
    return f"{settings.SITE_URL.rstrip('/')}/account/listings"
