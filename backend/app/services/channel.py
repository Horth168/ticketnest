"""Public TicketNest Telegram channel: new concerts, new tickets and price drops are posted automatically,
each with Buy / Sell buttons under the post (and an "Open in Telegram app" button for the Mini App).

The bot must be an admin of the channel with "Post messages" allowed. The channel is set in
Admin -> Settings -> Telegram (e.g. @ticketnestchannel). Nothing private is posted: no seller names,
contacts or payout details, only what the public concert page already shows.
"""
from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Concert, TicketListing
from app.services import telegram as tg
from app.services.settings_store import get_setting
from app.utils import as_aware, fmt_local, fmt_usd2, utcnow

e = tg.e


def clean_channel(value: str | None) -> str:
    """Accepts @name, name, t.me/name, https://t.me/name or a numeric -100... id."""
    v = (value or "").strip()
    if not v:
        return ""
    if re.fullmatch(r"-?\d{5,20}", v):
        return v
    m = re.fullmatch(r"(?:https?://)?(?:t(?:elegram)?\.me/)?@?([A-Za-z][A-Za-z0-9_]{3,31})/?", v)
    if not m:
        raise ValueError("Enter the channel as @name or https://t.me/name")
    return "@" + m.group(1)


def target(db: Session) -> str:
    cfg = get_setting(db, "telegram")
    if not cfg.get("channel_posts", True):
        return ""
    return cfg.get("channel_id") or ""


def _site() -> str:
    site = settings.SITE_URL.rstrip("/")
    return site if site.startswith("https://") else ""


def buttons(db: Session, concert: Concert | None = None) -> list[list[dict]] | None:
    site, rows = _site(), []
    if site:
        if concert is not None:
            rows.append([{"text": "🎫 Buy tickets", "url": f"{site}/concerts/{concert.slug}"},
                         {"text": "💸 Sell tickets", "url": f"{site}/sell?concert={concert.slug}"}])
        else:
            rows.append([{"text": "🎫 Buy tickets", "url": f"{site}/concerts"},
                         {"text": "💸 Sell tickets", "url": f"{site}/sell"}])
    app = get_setting(db, "telegram").get("mini_app_url") or ""
    if app.startswith("https://"):
        rows.append([{"text": "📱 Open TicketNest in Telegram", "url": app}])
    return rows or None


def _poster(concert: Concert) -> str | None:
    url = concert.poster_url or ""
    return url if url.startswith("https://") else None


def _when(concert: Concert, at) -> str:
    days, at = concert.days, as_aware(at)
    text = fmt_local(at, "%a %d %b %Y, %H:%M")
    if len(days) > 1 and at is not None:
        for i, d in enumerate(days):
            if abs((d - at).total_seconds()) < 60:
                return f"Day {i + 1} · {text}"
    return text


def _concert_head(concert: Concert) -> str:
    return (f"🎤 <b>{e(concert.artist.name)}</b> · {e(concert.title)}\n"
            f"📍 {e(concert.venue)}, {e(concert.city)}, {e(concert.country)}\n")


def post_listing(db: Session, listing: TicketListing, *, price_drop_from: int | None = None) -> bool:
    """A ticket just went on sale (or got cheaper). Posted once per listing; a price drop is posted again."""
    chat = target(db)
    if not chat or listing.concert.is_demo or not listing.concert.is_published or listing.available <= 0:
        return False
    if price_drop_from is None and listing.channel_posted_at is not None:
        return False
    from app.services.pricing import buyer_unit_price
    c = listing.concert
    price = buyer_unit_price(db, listing.price_cents)
    if price_drop_from is not None:
        old = buyer_unit_price(db, price_drop_from)
        head = "💸 <b>PRICE DROP</b>"
        price_line = f"💰 <s>{fmt_usd2(old)}</s> → <b>{fmt_usd2(price)}</b> per ticket"
    else:
        head = "🎫 <b>NEW TICKET ON SALE</b>"
        price_line = f"💰 <b>{fmt_usd2(price)}</b> per ticket"
    seat = f" · {e(listing.seat_info)}" if listing.seat_info else ""
    text = (f"{head}\n\n{_concert_head(c)}"
            f"📅 {e(_when(c, listing.event_at))}\n"
            f"💺 <b>{e(listing.category.name)}</b>{seat}\n"
            f"🎟 {listing.available} ticket{'s' if listing.available != 1 else ''} available\n"
            f"{price_line}\n\n"
            "✅ Checked by TicketNest · 💳 Pay with KHQR · 📲 Ticket sent on Telegram")
    tg.queue(db, chat, text, kind="channel_listing", buttons=buttons(db, c), photo=_poster(c))
    listing.channel_posted_at = listing.channel_posted_at or utcnow()
    return True


def post_concert(db: Session, concert: Concert, *, force: bool = False) -> bool:
    """A concert was published: tell the channel so fans can buy, or list their own tickets."""
    chat = target(db)
    if not chat or concert.is_demo or not concert.is_published:
        return False
    if concert.channel_posted_at is not None and not force:
        return False
    days = "\n".join(f"📅 {e(_when(concert, d))}" for d in concert.days)
    text = (f"🆕 <b>NEW CONCERT ON TICKETNEST</b>\n\n{_concert_head(concert)}{days}\n\n"
            "Have a ticket you can't use? Sell it safely on TicketNest.\n"
            "Looking for one? Tap Buy to see the tickets on sale.")
    tg.queue(db, chat, text, kind="channel_concert", buttons=buttons(db, concert), photo=_poster(concert))
    concert.channel_posted_at = concert.channel_posted_at or utcnow()
    return True


def welcome(db: Session) -> tuple[str, list[list[dict]] | None]:
    """A general post with Buy / Sell buttons, to pin at the top of the channel."""
    text = ("🎫 <b>TicketNest — K-pop concert tickets in Cambodia</b>\n\n"
            "Buy and sell concert tickets safely:\n"
            "✅ Every ticket is checked by our team before it goes on sale\n"
            "💳 Pay with KHQR (ABA, ACLEDA, Wing and every Bakong bank)\n"
            "📲 Your ticket is sent to you on Telegram\n"
            "🛡 Sellers are paid only after the concert, so your money is protected\n\n"
            "New tickets and price drops are posted here. Turn on notifications 🔔")
    return text, buttons(db)
