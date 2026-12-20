"""The background loop leaves the database alone when there is nothing to do, so Neon can sleep."""
from datetime import timedelta

import pytest
from sqlalchemy import event

from app import main
from app.database import SessionLocal, engine
from app.models import Order
from app.services import job_clock
from app.utils import utcnow
from conftest import checkout, create_listing


@pytest.fixture
def clock(monkeypatch):
    now = {"t": 1_800_000_000.0}      # exactly on a clock hour
    monkeypatch.setattr(job_clock.time, "time", lambda: now["t"])
    monkeypatch.setattr(job_clock, "_hour", None)
    monkeypatch.setattr(job_clock, "_open", True)
    monkeypatch.setattr(job_clock, "_poked", 0.0)
    return now


@pytest.fixture
def queries():
    seen = []
    hook = lambda conn, cur, statement, *a: seen.append(statement)  # noqa: E731
    event.listen(engine, "before_cursor_execute", hook)
    yield seen
    event.remove(engine, "before_cursor_execute", hook)


def test_idle_minutes_never_touch_the_database(client, clock, queries):
    main._run_jobs()
    assert queries                                  # the hourly pass
    queries.clear()
    for _ in range(59):
        clock["t"] += 60
        main._run_jobs()
    assert queries == []
    clock["t"] += 60
    main._run_jobs()
    assert queries                                  # next hour


def test_unpaid_checkout_is_released_within_a_minute(client, setup, clock, queries):
    main._run_jobs()
    l = create_listing(client, setup, qty=1)
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    number = checkout(client, setup["buyer"], l["id"]).json()["order_number"]
    clock["t"] += 600                               # well past the first five minutes: the order keeps it watching
    main._run_jobs()
    assert job_clock.watching()
    with SessionLocal() as s:
        o = s.query(Order).filter_by(order_number=number).one()
        o.expires_at = o.payments[0].expires_at = utcnow() - timedelta(minutes=30)
        s.commit()
    clock["t"] += 60
    main._run_jobs()
    with SessionLocal() as s:
        assert s.query(Order).filter_by(order_number=number).one().status.value == "cancelled"
    queries.clear()
    clock["t"] += 60
    main._run_jobs()
    assert queries == []                            # nothing left to watch


def test_failed_check_is_tried_again_the_next_minute(clock, monkeypatch):
    from app.services import orders as svc
    calls = []

    def down(db):
        calls.append(1)
        raise RuntimeError("database down")
    monkeypatch.setattr(svc, "expire_due", down)
    main._run_jobs()
    clock["t"] += 60
    main._run_jobs()
    assert len(calls) == 2
