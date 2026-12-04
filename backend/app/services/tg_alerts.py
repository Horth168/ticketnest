"""One-tap Telegram alerts: the website links to t.me/<bot>?start=<code>; pressing Start turns alerts on.

This only decides where messages are sent. It never connects a Telegram account for signing in, so a
leaked link can't give anyone access to the TicketNest account.
"""
from __future__ import annotations

import hashlib
import hmac
import time

from sqlalchemy.orm import Session

from app.config import settings
from app.models import TelegramUser, User

VALID_SECONDS = 3 * 3600


def _sign(uid: int, exp: int) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"tg-alerts:{uid}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def code_for(user: User, now: float | None = None) -> str:
    exp = int(now or time.time()) + VALID_SECONDS
    return f"alerts_{user.id}_{exp}_{_sign(user.id, exp)}"      # Telegram allows 64 characters: A-Z a-z 0-9 _ -


def user_from(db: Session, code: str) -> User | None:
    try:
        kind, uid, exp, sig = code.split("_")
        uid, exp = int(uid), int(exp)
    except ValueError:
        return None
    if kind != "alerts" or exp < time.time() or not hmac.compare_digest(sig.encode(), _sign(uid, exp).encode()):
        return None
    user = db.get(User, uid)
    return user if user and user.is_active else None


def chat_of(db: Session, user: User) -> int | None:
    """The private chat the bot may write to, or None."""
    for cid in (user.alert_chat_id, user.telegram_id):
        if cid and db.query(TelegramUser.id).filter_by(telegram_id=cid, can_message=True).first():
            return cid
    return None
