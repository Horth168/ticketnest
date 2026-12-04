"""Buyers and sellers leave a Telegram username, or a phone number when they have no username."""
from conftest import checkout, create_listing

from app.utils import telegram_link
from test_duplicate_listing import _list


def test_phone_numbers_open_a_telegram_chat():
    for phone in ("012 345 678", "12345678", "+855 12 345 678", "85512345678", "0085512345678"):
        assert telegram_link("", phone) == "https://t.me/+85512345678", phone
    assert telegram_link("", "+66812345678") == "https://t.me/+66812345678"
    assert telegram_link("sok", "012345678") == "https://t.me/sok" and telegram_link("", "") == ""


def test_seller_needs_username_or_phone(client, setup):
    r = _list(client, setup, contact_telegram="", contact_phone="")
    assert r.status_code == 422 and "phone number" in r.json()["detail"]
    assert _list(client, setup, contact_telegram="", contact_phone="123").status_code == 422
    l = _list(client, setup, contact_telegram="", contact_phone="012 345 678")
    assert l.status_code == 201, l.text
    d = client.get(f"/api/admin/listings/{l.json()['id']}", headers=setup["admin"]).json()
    assert d["contact_label"] == "012345678" and d["contact_link"] == "https://t.me/+85512345678"


def test_buyer_needs_username_or_phone(client, setup):
    l = create_listing(client, setup)
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    assert checkout(client, setup["buyer"], l["id"], telegram="").status_code == 422
    r = client.post("/api/orders", headers=setup["buyer"], json={
        "listing_id": l["id"], "quantity": 1, "contact_name": "Dara Buyer", "contact_phone": "012 345 678",
        "idempotency_key": "key-00000009", "accept_terms": True})
    assert r.status_code == 201, r.text
    assert r.json()["contact"]["link"] == "https://t.me/+85512345678"
