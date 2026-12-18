"""Listing review actions, shared by the admin dashboard and the Telegram bot buttons."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import ListingStatus, TicketListing, User
from app.services import audit, inventory, notify
from app.utils import utcnow

S = ListingStatus


def approve(db: Session, listing: TicketListing, actor: User | None, label: str = "") -> None:
    if listing.status not in (S.pending, S.rejected, S.disabled):
        raise HTTPException(409, f"Listing #{listing.id} is {listing.status.value}, not waiting for approval")
    listing.status = S.approved
    if listing.category.is_proposed:
        # the seller's own category becomes a permanent category of this concert
        listing.category.is_proposed = False
        listing.category.is_active = True
        audit.log(db, "category.approve", "category", listing.category.id, actor=actor, label=label,
                  data={"name": listing.category.name, "concert_id": listing.concert_id})
    listing.reviewed_by_id = actor.id if actor else None
    listing.reviewed_at = utcnow()
    listing.rejection_reason = ""
    audit.log(db, "listing.approve", "listing", listing.id, actor=actor, label=label)
    db.flush()
    listing.status = S.available            # approved listings go on sale straight away
    db.flush()
    inventory.refresh_status(db, listing)   # -> sold if every ticket was already sold before an edit
    notify.listing_reviewed(db, listing, True, actor.full_name if actor else label)
    if listing.status == S.available:
        notify.concert_alerts(db, listing)
        from app.services import channel
        # an edited ticket that comes back cheaper is announced as a price drop, not as a new ticket
        old = listing.last_live_price_cents
        dropped = listing.channel_posted_at is not None and old is not None and listing.price_cents < old
        channel.post_listing(db, listing, price_drop_from=old if dropped else None)
        listing.last_live_price_cents = listing.price_cents


def reject(db: Session, listing: TicketListing, reason: str, actor: User | None, label: str = "") -> None:
    if listing.status not in (S.pending, S.approved, S.available, S.disabled):
        raise HTTPException(409, f"Listing #{listing.id} is {listing.status.value}")
    if listing.quantity_reserved:
        raise HTTPException(409, "A buyer is paying for these tickets right now; try again in a few minutes")
    listing.status = S.rejected
    listing.rejection_reason = (reason or "Ticket proof could not be verified")[:500]
    listing.reviewed_by_id = actor.id if actor else None
    listing.reviewed_at = utcnow()
    audit.log(db, "listing.reject", "listing", listing.id, actor=actor, label=label, data={"reason": reason})
    notify.listing_reviewed(db, listing, False, actor.full_name if actor else label)


def disable(db: Session, listing: TicketListing, actor: User) -> None:
    if listing.quantity_reserved:
        raise HTTPException(409, "A buyer is paying for these tickets right now; try again in a few minutes")
    if listing.status in (S.sold, S.cancelled):
        raise HTTPException(409, f"Listing is already {listing.status.value}")
    listing.status = S.disabled
    audit.log(db, "listing.disable", "listing", listing.id, actor=actor)


def enable(db: Session, listing: TicketListing, actor: User) -> None:
    if listing.status not in (S.disabled, S.paused):
        raise HTTPException(409, "Listing is not disabled")
    listing.still_confirmed_at = utcnow()
    listing.status = S.available
    db.flush()
    inventory.refresh_status(db, listing)
    audit.log(db, "listing.enable", "listing", listing.id, actor=actor)


def resolve_show_day(concert, value) -> "datetime | None":
    """Which show day a listing is for. One-day concerts: None (the concert's date). Multi-day concerts: the
    seller must pick one of the concert's days, and it must not have started yet."""
    from datetime import datetime
    from app.utils import as_aware
    days = concert.days
    if len(days) == 1:
        return None
    if value in (None, ""):
        raise HTTPException(422, "Choose which show day your tickets are for")
    try:
        want = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, "Choose which show day your tickets are for")
    want = as_aware(want)
    day = next((d for d in days if abs((d - want).total_seconds()) < 60), None)
    if day is None:
        raise HTTPException(422, "That show day is not one of this concert's dates")
    if day < utcnow():
        raise HTTPException(400, "That show day has already started")
    return day


def propose_category(db: Session, concert, name: str, user: User):
    """A seller's ticket category isn't listed: use a matching one if it exists (same name, any case),
    otherwise add it hidden (is_proposed) until an admin approves a listing that uses it."""
    from sqlalchemy import func
    from app.models import TicketCategory
    from app.utils import clean_text
    name = " ".join(clean_text(name, 80).split())
    if len(name) < 1:
        raise HTTPException(422, "Enter your ticket category, e.g. CAT 8")
    same = (db.query(TicketCategory).filter(TicketCategory.concert_id == concert.id,
                                           func.lower(TicketCategory.name) == name.lower()).first())
    if same:
        if not same.is_active and not same.is_proposed:
            raise HTTPException(400, f"'{same.name}' is not on sale for this concert")
        return same
    waiting = (db.query(func.count(TicketCategory.id))
               .filter(TicketCategory.concert_id == concert.id, TicketCategory.is_proposed.is_(True)).scalar())
    if waiting >= 20:
        raise HTTPException(429, "Too many new categories are waiting for review for this concert. Please contact support.")
    order = db.query(func.coalesce(func.max(TicketCategory.sort_order), 0)).filter(TicketCategory.concert_id == concert.id).scalar()
    cat = TicketCategory(concert_id=concert.id, name=name, is_active=False, is_proposed=True, sort_order=order + 1)
    db.add(cat)
    db.flush()
    audit.log(db, "category.propose", "category", cat.id, actor=user, data={"name": name, "concert_id": concert.id})
    return cat


ACTIVE_FOR_DUPLICATES = (ListingStatus.pending, ListingStatus.approved, ListingStatus.available, ListingStatus.reserved,
                         ListingStatus.paused)


def _seat_key(seat: str | None) -> str:
    import re
    return re.sub(r"[^a-z0-9]", "", (seat or "").lower())


def find_duplicate(db: Session, *, seller_id: int | None, concert_id: int, category_id: int, show_at, seat_info: str,
                   exclude_id: int | None = None) -> TicketListing | None:
    """The same seller's still-active listing for the same concert, show day, category and seat: very likely the
    same physical ticket listed twice (e.g. relisted at a lower price), which could be sold to two buyers."""
    from app.utils import as_aware
    if seller_id is None:
        return None
    q = db.query(TicketListing).filter(TicketListing.seller_id == seller_id, TicketListing.concert_id == concert_id,
                                       TicketListing.category_id == category_id,
                                       TicketListing.status.in_(ACTIVE_FOR_DUPLICATES))
    if exclude_id:
        q = q.filter(TicketListing.id != exclude_id)
    want_day, want_seat = (as_aware(show_at) if show_at else None), _seat_key(seat_info)
    for l in q.order_by(TicketListing.id):
        day = as_aware(l.show_at) if l.show_at else None
        same_day = (day is None and want_day is None) or bool(day and want_day and abs((day - want_day).total_seconds()) < 60)
        if same_day and _seat_key(l.seat_info) == want_seat:
            return l
    return None
