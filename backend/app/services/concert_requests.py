"""Concert requests: a customer asks TicketNest to add a concert that isn't listed yet, so they can sell for it.

Flow: customer submits → admin group gets a Telegram alert with Approve / Reject buttons (and the admin
dashboard shows it) → on approval the concert is created and published (or linked to an existing one if it
is already on TicketNest) → the customer gets a Telegram message and an email, and can list tickets.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (Artist, Concert, ConcertRequest, ConcertRequestStatus, ConcertStatus, TicketCategory, User)
from app.services import audit, notify, telegram as tg
from app.utils import as_aware, clean_text, fmt_local, iso, slugify, utcnow

MAX_PENDING_PER_USER = 3
REVIEW_HOURS = "2–3 hours"
DEFAULT_CATEGORIES = ["General"]


def _unique_slug(db: Session, model, base: str) -> str:
    slug, n = base or "item", 2
    while db.query(model.id).filter_by(slug=slug).first():
        slug = f"{base}-{n}"
        n += 1
    return slug


def parse_categories(text: str) -> list[str]:
    out = []
    for part in (text or "").replace("\n", ",").replace(";", ",").split(","):
        name = clean_text(part, 80).strip()
        if name and name.lower() not in [x.lower() for x in out]:
            out.append(name)
    return out[:12]


def existing_match(db: Session, artist_name: str, starts_at) -> Concert | None:
    """A concert already on TicketNest by the same artist within a day of the requested date."""
    start = as_aware(starts_at)
    return (db.query(Concert).join(Artist)
            .filter(func.lower(Artist.name) == artist_name.strip().lower(),
                    Concert.starts_at >= start - timedelta(days=1), Concert.starts_at <= start + timedelta(days=1),
                    Concert.is_demo.is_(False))
            .order_by(Concert.starts_at).first())


# words that say nothing about WHICH concert it is
_FILLER = {"the", "a", "an", "of", "in", "at", "and", "x", "live", "world", "tour", "concert", "fan", "fanmeeting",
           "meeting", "fancon", "asia", "encore", "show", "day", "2024", "2025", "2026", "2027"}
SAME_SHOW_DAYS = 2


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text or "").lower()))


def _same_artist(concert: Concert, artist_name: str, title: str = "") -> bool:
    """True when the request is clearly about this concert's artist, even if the customer typed the tour name
    into the artist box ("BTS WORLD TOUR ARIRANG") or the name in another case/spacing."""
    asked = _words(f"{artist_name} {title}")
    artist = _words(concert.artist.name) - _FILLER
    if artist and artist <= asked:
        return True
    typed = _words(artist_name) - _FILLER
    return bool(typed) and typed <= (_words(f"{concert.artist.name} {concert.title}") - _FILLER)


def _same_dates(concert: Concert, starts_at) -> bool:
    start = as_aware(starts_at)
    return concert.days[0] - timedelta(days=SAME_SHOW_DAYS) <= start <= concert.last_at + timedelta(days=SAME_SHOW_DAYS)


def listed_matches(db: Session, artist_name: str, title: str = "", starts_at=None, limit: int = 3) -> list[Concert]:
    """Upcoming concerts already on TicketNest that the customer is probably asking for. With a date, only
    shows within a couple of days of it count; without one (while typing), any upcoming show by that artist."""
    if len((artist_name or "").strip()) < 2:
        return []
    rows = (db.query(Concert).join(Artist)
            .filter(Concert.is_published.is_(True), Concert.is_demo.is_(False), Concert.ends_at >= utcnow(),
                    Concert.status != ConcertStatus.cancelled)
            .order_by(Concert.starts_at).all())
    out = [c for c in rows if _same_artist(c, artist_name, title) and (starts_at is None or _same_dates(c, starts_at))]
    return out[:limit]


def match_out(c: Concert) -> dict:
    return {"id": c.id, "slug": c.slug, "title": c.title, "artist": c.artist.name, "city": c.city,
            "venue": c.venue, "starts_at": iso(c.starts_at), "days": [iso(d) for d in c.days],
            "poster_url": getattr(c, "poster_url", None)}


def out(r: ConcertRequest, *, admin: bool = False, db: Session | None = None) -> dict:
    d = {"id": r.id, "artist_name": r.artist_name, "title": r.title, "venue": r.venue, "city": r.city,
         "country": r.country, "starts_at": iso(r.starts_at), "categories": r.categories, "link": r.link,
         "notes": r.notes, "status": r.status.value, "admin_note": r.admin_note, "created_at": iso(r.created_at),
         "reviewed_at": iso(r.reviewed_at),
         "concert": ({"id": r.concert.id, "slug": r.concert.slug, "title": r.concert.title,
                      "is_published": r.concert.is_published} if r.concert else None)}
    if admin:
        u = r.user
        d["user"] = ({"id": u.id, "name": u.full_name, "email": u.email, "telegram_username": u.telegram_username}
                     if u else None)
        if db is not None and r.status == ConcertRequestStatus.pending:
            m = existing_match(db, r.artist_name, r.starts_at)
            d["possible_duplicate"] = {"id": m.id, "title": m.title, "starts_at": iso(m.starts_at)} if m else None
    return d


def create(db: Session, user: User, data: dict) -> ConcertRequest:
    pending = db.query(func.count(ConcertRequest.id)).filter(
        ConcertRequest.user_id == user.id, ConcertRequest.status == ConcertRequestStatus.pending).scalar()
    if pending >= MAX_PENDING_PER_USER:
        raise HTTPException(429, f"You already have {pending} requests waiting. Please wait until our team has checked them.")
    if as_aware(data["starts_at"]) < utcnow():
        raise HTTPException(422, "This concert date is in the past")
    listed = listed_matches(db, data["artist_name"], data.get("title", ""), data["starts_at"], limit=1)
    if listed:
        c = listed[0]
        raise HTTPException(409, f"{c.title} ({fmt_local(c.starts_at, '%d %b %Y')}) is already on TicketNest, so there is "
                                 "no need to request it. Pick it from the list and sell your tickets right away.")
    start = as_aware(data["starts_at"])
    for old in (db.query(ConcertRequest).filter(ConcertRequest.user_id == user.id,
                                                ConcertRequest.status != ConcertRequestStatus.approved,
                                                ConcertRequest.created_at >= utcnow() - timedelta(days=30)).all()):
        same = (_words(old.artist_name) - _FILLER) & (_words(data["artist_name"]) - _FILLER)
        if not same or abs(as_aware(old.starts_at) - start) > timedelta(days=SAME_SHOW_DAYS):
            continue
        if old.status == ConcertRequestStatus.pending:
            raise HTTPException(409, "You already asked us to add this concert. Our team is checking it and will "
                                     "message you soon, there is no need to send it again.")
        why = f" Reason: {old.admin_note}" if old.admin_note else ""
        raise HTTPException(409, "Our team already checked this concert request and could not approve it." + why +
                                 " Please don't send it again. If you think this is a mistake, message our support on Telegram.")
    r = ConcertRequest(user_id=user.id, **data)
    db.add(r)
    db.flush()
    audit.log(db, "concert_request.create", "concert_request", r.id, actor=user, data={"title": r.title})
    _alert_admins(db, r)
    return r


def _when(r: ConcertRequest) -> str:
    return fmt_local(r.starts_at, "%a %d %b %Y, %H:%M")


def buttons(request_id: int) -> list[list[dict]]:
    return [[{"text": "✅ Approve & publish", "callback_data": f"creq:ok:{request_id}"},
             {"text": "❌ Reject", "callback_data": f"creq:no:{request_id}"}]]


def _alert_admins(db: Session, r: ConcertRequest) -> None:
    e = tg.e
    u = r.user
    who = (u.full_name if u else "?") + (f" (@{u.telegram_username})" if u and u.telegram_username else
                                         f" ({u.email})" if u and u.email else "")
    dup = existing_match(db, r.artist_name, r.starts_at)
    dup_line = f"\n⚠️ Similar concert already on TicketNest: <b>{e(dup.title)}</b> ({e(fmt_local(dup.starts_at, '%d %b %Y'))}). Approving links the request to it." if dup else ""
    text = (f"🎤 <b>{notify._site(db)} — CONCERT REQUEST</b>\nRequest: #{r.id}\nFrom: {e(who)}\n"
            f"Artist: <b>{e(r.artist_name)}</b>\nConcert: {e(r.title)}\nDate: {e(_when(r))}\n"
            f"Venue: {e(r.venue)}, {e(r.city)}, {e(r.country)}\n"
            f"Ticket types: {e(r.categories or '-')}\n"
            + (f"Link: {e(r.link)}\n" if r.link else "") + (f"Notes: {e(r.notes)}\n" if r.notes else "")
            + f"Status: <b>Waiting for review</b> (customer was told {REVIEW_HOURS}){dup_line}"
            + notify._admin_link("/concert-requests"))
    tg.queue_admin(db, text, kind="concert_request", buttons=buttons(r.id))


def approve(db: Session, r: ConcertRequest, actor: User | None, *, label: str = "", overrides: dict | None = None,
            link_concert_id: int | None = None) -> Concert:
    if r.status != ConcertRequestStatus.pending:
        raise HTTPException(409, f"This request was already {r.status.value}")
    ov = overrides or {}
    if link_concert_id:
        concert = db.get(Concert, link_concert_id)
        if not concert:
            raise HTTPException(404, "Concert not found")
    else:
        concert = None if ov else existing_match(db, r.artist_name, r.starts_at)
    if concert is None:
        artist_name = clean_text(ov.get("artist_name") or r.artist_name, 120)
        artist = db.query(Artist).filter(func.lower(Artist.name) == artist_name.lower()).first()
        if not artist:
            artist = Artist(name=artist_name, slug=_unique_slug(db, Artist, slugify(artist_name)))
            db.add(artist)
            db.flush()
        title = ov.get("title") or r.title
        city = ov.get("city") or r.city
        concert = Concert(artist_id=artist.id, title=title, venue=ov.get("venue") or r.venue, city=city,
                          country=ov.get("country") or r.country, starts_at=ov.get("starts_at") or r.starts_at,
                          status=ConcertStatus.scheduled, is_published=True,
                          slug=_unique_slug(db, Concert, slugify(f"{artist.name} {title} {city}")))
        db.add(concert)
        cats = parse_categories(ov.get("categories") if ov.get("categories") is not None else r.categories)
        for i, name in enumerate(cats or DEFAULT_CATEGORIES):
            concert.categories.append(TicketCategory(name=name, sort_order=i))
        db.flush()
        from app.services import channel
        channel.post_concert(db, concert)
        notify.followers_new_concert(db, concert)
    elif not concert.is_published and not concert.is_demo:
        concert.is_published = True
    r.status = ConcertRequestStatus.approved
    r.concert_id = concert.id
    r.reviewed_by_id = actor.id if actor else None
    r.reviewed_at = utcnow()
    db.flush()
    audit.log(db, "concert_request.approve", "concert_request", r.id, actor=actor, label=label,
              data={"concert_id": concert.id})
    site = settings.SITE_URL.rstrip("/")
    notify.to_user(db, r.user, f"✅ Your concert request is approved: <b>{tg.e(concert.title)}</b> is now on "
                                f"TicketNest. You can list your tickets now.", kind="concert_request",
                   buttons=[[{"text": "🎫 Sell my tickets", "url": f"{site}/sell?concert={concert.slug}"}]]
                   if site.startswith("https://") else None)
    from app.services import email as mail
    mail.send_concert_request_result(r, concert, approved=True)
    return concert


def reject(db: Session, r: ConcertRequest, reason: str, actor: User | None, *, label: str = "") -> None:
    if r.status != ConcertRequestStatus.pending:
        raise HTTPException(409, f"This request was already {r.status.value}")
    r.status = ConcertRequestStatus.rejected
    r.admin_note = clean_text(reason or "", 500)
    r.reviewed_by_id = actor.id if actor else None
    r.reviewed_at = utcnow()
    db.flush()
    audit.log(db, "concert_request.reject", "concert_request", r.id, actor=actor, label=label,
              data={"reason": r.admin_note})
    why = f"\nReason: {tg.e(r.admin_note)}" if r.admin_note else ""
    notify.to_user(db, r.user, f"Your request to add <b>{tg.e(r.title)}</b> was not approved.{why}",
                   kind="concert_request")
    from app.services import email as mail
    mail.send_concert_request_result(r, None, approved=False)
