"""When the background loop may touch the database.

Neon bills (and, on the free plan, limits) the hours its database is awake, and it only falls asleep after five
minutes without a query. Checking every job every minute kept it awake all day and used up the month's quota.

So: all jobs run once per clock hour, and the only job that is urgent to the minute (releasing tickets held by unpaid
checkouts) runs every minute while a checkout is open. With no open checkout and no visitors, nothing is queried.
"""
from __future__ import annotations

import threading
import time

WATCH_AFTER_CHECKOUT = 300   # keep watching this long after a checkout starts, even if it isn't committed yet
_lock = threading.Lock()
_hour: int | None = None     # the last clock hour in which every job ran
_open = True                 # are there unpaid checkouts? (assume yes until the database says no)
_poked = 0.0


def checkout_started() -> None:
    global _open, _poked
    with _lock:
        _open, _poked = True, time.time()


def hourly_due(now: float | None = None) -> bool:
    """True once per clock hour (and at startup)."""
    global _hour
    hour = int((time.time() if now is None else now) // 3600)
    with _lock:
        if hour == _hour:
            return False
        _hour = hour
        return True


def watching() -> bool:
    with _lock:
        return _open


def checked(open_orders: int, now: float | None = None) -> None:
    """The database was asked how many checkouts are still unpaid."""
    global _open
    now = time.time() if now is None else now
    with _lock:
        _open = open_orders > 0 or now - _poked < WATCH_AFTER_CHECKOUT
