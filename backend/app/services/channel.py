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
    """Coloured buttons under each post: Buy (green), Sell (red), Open the Mini App (blue).
    Telegram allows three colours: "success" green, "primary" blue, "danger" red."""
    site, rows = _site(), []
    if site:
        buy = f"{site}/concerts/{concert.slug}" if concert is not None else f"{site}/concerts"
        sell = f"{site}/sell?concert={concert.slug}" if concert is not None else f"{site}/sell"
        rows.append([{"text": "🎫 Buy tickets", "url": buy, "style": "success"},
                     {"text": "💸 Sell tickets", "url": sell, "style": "danger"}])
    app = get_setting(db, "telegram").get("mini_app_url") or ""
    if app.startswith("https://"):
        rows.append([{"text": "📱 Open TicketNest in Telegram", "url": app, "style": "primary"}])
    return rows or None


def banner(db: Session) -> str | None:
    """The picture for general posts: the admin's own upload, else the TicketNest banner."""
    own = get_setting(db, "telegram").get("channel_image") or ""
    if own.startswith("https://"):
        return own
    site = _site()
    return f"{site}/og-image-v3.png" if site else None


def _poster(db: Session, concert: Concert) -> str | None:
    url = concert.poster_url or ""
    return url if url.startswith("https://") else banner(db)


def _when(concert: Concert, at) -> str:
    days, at = concert.days, as_aware(at)
    text = fmt_local(at, "%a %d %b %Y, %H:%M")
    if len(days) > 1 and at is not None:
        for i, d in enumerate(days):
            if abs((d - at).total_seconds()) < 60:
                return f"Day {i + 1} · {text}"
    return text


def _tags(concert: Concert) -> str:
    """#BTS #KualaLumpur: fans can tap a tag to see every post for that artist or city."""
    out = []
    for v in (concert.artist.name, concert.city):
        tag = re.sub(r"[^\w]", "", v or "", flags=re.UNICODE)
        if tag and f"#{tag}" not in out:
            out.append(f"#{tag}")
    return " ".join(out)


def _concert_box(concert: Concert, when: str) -> str:
    return (f"<blockquote>🎤 <b>{e(concert.artist.name)}</b> · {e(concert.title)}\n"
            f"{when}"
            f"📍 {e(concert.venue)}, {e(concert.city)}</blockquote>\n")


TRUST = "✅ Checked by TicketNest  ·  💳 KHQR  ·  📲 Sent on Telegram"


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
        head = "🔥 <b>PRICE DROP</b> 🔥"
        price_line = f"💰 <s>{fmt_usd2(old)}</s>  ➜  <b>{fmt_usd2(price)}</b> per ticket"
    else:
        head = "🎫 <b>NEW TICKET ON SALE</b>"
        price_line = f"💰 <b>{fmt_usd2(price)}</b> per ticket"
    seat = f" · {e(listing.seat_info)}" if listing.seat_info else ""
    left = listing.available
    text = (f"{head}\n\n"
            + _concert_box(c, f"📅 {e(_when(c, listing.event_at))}\n")
            + f"<blockquote>💺 <b>{e(listing.category.name)}</b>{seat}\n"
              f"🎟 {left} ticket{'s' if left != 1 else ''} left\n"
              f"{price_line}</blockquote>\n"
            + f"{TRUST}\n{_tags(c)}")
    tg.queue(db, chat, text, kind="channel_listing", buttons=buttons(db, c), photo=_poster(db, c))
    listing.channel_posted_at = listing.channel_posted_at or utcnow()
    return True


def post_concert(db: Session, concert: Concert, *, force: bool = False) -> bool:
    """A concert was published: tell the channel so fans can buy, or list their own tickets."""
    chat = target(db)
    if not chat or concert.is_demo or not concert.is_published:
        return False
    if concert.channel_posted_at is not None and not force:
        return False
    days = "".join(f"📅 {e(_when(concert, d))}\n" for d in concert.days)
    text = ("🆕 <b>NEW CONCERT ON TICKETNEST</b>\n\n"
            + _concert_box(concert, days)
            + "🙋 Have a ticket you can't use? Tap <b>Sell</b> and list it in minutes.\n"
              "👀 Looking for one? Tap <b>Buy</b> to see every ticket on sale.\n\n"
            + f"{TRUST}\n{_tags(concert)}")
    tg.queue(db, chat, text, kind="channel_concert", buttons=buttons(db, concert), photo=_poster(db, concert))
    concert.channel_posted_at = concert.channel_posted_at or utcnow()
    return True


def welcome(db: Session) -> tuple[str, list[list[dict]] | None, str | None]:
    """A general post with a picture and Buy / Sell buttons, to pin at the top of the channel."""
    text = ("🎫 <b>TicketNest៖ ទិញ និងលក់សំបុត្រប្រគុំតន្ត្រី K-pop</b>\n"
            "📍 មានមូលដ្ឋាននៅកម្ពុជា\n\n"
            "<blockquote>✅ ក្រុមការងារយើងពិនិត្យសំបុត្រគ្រប់សន្លឹក\n"
            "💳 បង់ប្រាក់តាម KHQR\n"
            "📲 ផ្ញើសំបុត្រជូនអ្នកតាម Telegram\n"
            "🛡 អ្នកលក់ទទួលបានប្រាក់ក្រោយការប្រគុំតន្ត្រីចប់ប៉ុណ្ណោះ</blockquote>\n"
            "🎫 <b>TicketNest: buy and sell K-pop concert tickets</b>\n"
            "📍 Based in Cambodia\n\n"
            "<blockquote>✅ Every ticket is checked by our team\n"
            "💳 Pay with KHQR\n"
            "📲 Your ticket is sent on Telegram\n"
            "🛡 Sellers are paid only after the concert</blockquote>\n"
            "🔔 សំបុត្រថ្មីបង្ហោះនៅទីនេះមុនគេ។ New tickets are posted here first. Turn on notifications!")
    return text, buttons(db), banner(db)
