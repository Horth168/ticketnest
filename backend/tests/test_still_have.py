from datetime import timedelta

import pytest
from conftest import TG_SENT, checkout, create_listing

from app.database import SessionLocal
from app.models import TelegramUser, TicketListing, User
from app.routers.telegram import handle_update
from app.services import email as mail, still_have
from app.utils import utcnow


@pytest.fixture
def listing(client, setup, monkeypatch):
    monkeypatch.setattr(still_have, "DAYTIME", range(24))
    with SessionLocal() as s:
        s.query(User).filter_by(email="seller@example.com").one().alert_chat_id = 4242
        s.add(TelegramUser(telegram_id=4242, can_message=True))
        s.commit()
    l = create_listing(client, setup)
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    return l["id"]


def age(lid, days, asked=None):
    with SessionLocal() as s:
        l = s.get(TicketListing, lid)
        l.created_at = l.reviewed_at = utcnow() - timedelta(days=days)
        l.still_confirmed_at = None
        l.still_asked_at = utcnow() - timedelta(days=asked) if asked is not None else None
        s.commit()


def run():
    TG_SENT.clear()
    mail.SYNC_FOR_TESTS.clear()
    with SessionLocal() as s:
        return still_have.run(s)


def status(client, setup, lid):
    return next(l for l in client.get("/api/sell/listings", headers=setup["seller"]).json() if l["id"] == lid)


def press(data, tid=4242):
    with SessionLocal() as s:
        handle_update(s, {"callback_query": {"id": "1", "from": {"id": tid}, "data": data,
                                             "message": {"message_id": 3, "chat": {"id": tid}}}})


def test_ask_then_hide_then_back_on_sale(client, setup, listing):
    assert run() == 0                                      # just listed
    age(listing, 4)
    assert run() == 1 and run() == 0                       # asked once
    assert status(client, setup, listing)["ask_still_have"]
    age(listing, 6, asked=1)
    assert run() == 0
    age(listing, 6, asked=2.1)
    assert run() == 1
    assert {m["kind"] for m in TG_SENT} == {"customer_still_have", "listing_paused"}
    assert [m["kind"] for m in mail.SYNC_FOR_TESTS] == ["still_have"]
    assert status(client, setup, listing)["status"] == "paused"
    assert checkout(client, setup["buyer"], listing).status_code >= 400     # buyers can't buy it

    press(f"own:yes:{listing}", tid=999)                   # a stranger can't answer
    assert status(client, setup, listing)["status"] == "paused"
    press(f"own:yes:{listing}")
    got = status(client, setup, listing)
    assert got["status"] == "available" and not got["ask_still_have"] and run() == 0


def test_sold_elsewhere_removes_it(client, setup, listing):
    url = f"/api/sell/listings/{listing}/still-have"
    assert client.post(url, headers=setup["buyer"], json={"have": False}).status_code == 404
    assert client.post(url, headers=setup["seller"], json={"have": False}).json()["status"] == "cancelled"
    press(f"own:yes:{listing}")
    assert status(client, setup, listing)["status"] == "cancelled"


def test_never_hidden_or_removed_while_a_buyer_is_paying(client, setup, listing):
    assert checkout(client, setup["buyer"], listing).status_code in (200, 201)
    age(listing, 9, asked=5)
    assert run() == 0
    assert client.post(f"/api/sell/listings/{listing}/still-have", headers=setup["seller"], json={"have": False}).status_code == 400


def test_admin_can_put_a_hidden_ticket_back(client, setup, listing):
    age(listing, 9, asked=5)
    assert run() == 1
    assert client.post(f"/api/admin/listings/{listing}/enable", headers=setup["admin"]).json()["status"] == "available"
    assert run() == 0


def test_quiet_at_night(client, setup, listing, monkeypatch):
    monkeypatch.setattr(still_have, "DAYTIME", range(0))
    age(listing, 9)
    assert run() == 0
