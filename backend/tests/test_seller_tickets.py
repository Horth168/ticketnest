from datetime import timedelta

import pytest
from conftest import TG_SENT, checkout, create_listing, payway_msg, png_bytes

from app.database import SessionLocal
from app.models import Order, TelegramUser, User
from app.services import email as mail, payway, seller_tickets
from app.utils import utcnow


@pytest.fixture
def sold(client, setup):
    with SessionLocal() as s:
        u = s.query(User).filter_by(email="seller@example.com").one()
        u.telegram_id = 4242
        s.add(TelegramUser(telegram_id=4242, can_message=True))
        s.commit()
    l = create_listing(client, setup)
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    o = checkout(client, setup["buyer"], l["id"]).json()
    with SessionLocal() as s:
        assert payway.handle(s, payway_msg("115.00", "880001")) == "matched"
    return o


def kinds(kind):
    return [m for m in TG_SENT if m["kind"] == kind]


def upload(client, headers, number, n=1, data=None):
    return client.post(f"/api/sell/sales/{number}/tickets", headers=headers,
                       files=[("files", (f"t{i}.png", data or png_bytes(), "image/png")) for i in range(n)])


def test_seller_is_told_and_uploads_the_ticket(client, setup, sold):
    msg = kinds("customer_seller_ticket")[0]
    assert msg["chat"] == "4242" and sold["order_number"] in msg["text"] and "$85.00" in msg["text"]
    assert "Dara" not in msg["text"]                      # never the buyer's details
    assert any(m["kind"] == "ticket_sold" for m in mail.SYNC_FOR_TESTS)

    sale = client.get("/api/sell/sales", headers=setup["seller"]).json()[0]
    assert sale["can_upload"] and sale["files"] == [] and "dara" not in str(sale).lower()
    assert client.get("/api/sell/sales", headers=setup["buyer"]).json() == []

    num = sold["order_number"]
    assert upload(client, setup["buyer"], num).status_code == 404
    assert upload(client, setup["seller"], num, data=b"<script>").status_code == 415
    r = upload(client, setup["seller"], num)
    assert r.status_code == 201 and len(r.json()["files"]) == 1
    assert upload(client, setup["seller"], num, n=10).status_code == 422
    assert kinds("seller_ticket_received")

    fid = r.json()["files"][0]["id"]
    assert client.get(f"/api/sell/sales/{num}/tickets/{fid}", headers=setup["seller"]).status_code == 200
    assert client.get(f"/api/sell/sales/{num}/tickets/{fid}", headers=setup["buyer"]).status_code == 404
    detail = client.get(f"/api/admin/orders/{sold['id']}", headers=setup["admin"]).json()
    assert detail["seller_tickets"][0]["id"] == fid
    url = f"/api/admin/orders/{sold['id']}/seller-tickets/{fid}"
    assert client.get(url, headers=setup["admin"]).status_code == 200
    assert client.get(url, headers=setup["seller"]).status_code == 403

    client.post(f"/api/admin/orders/{sold['id']}/deliver", headers=setup["admin"], data={"method": "telegram"})
    assert upload(client, setup["seller"], num).status_code == 400


def _asked(hours):
    with SessionLocal() as s:
        s.query(Order).one().seller_asked_at = utcnow() - timedelta(hours=hours)
        s.commit()
        return seller_tickets.remind_due(s)


def test_reminders_then_admin_alert_once(client, setup, sold):
    assert _asked(2) == 0
    assert _asked(13) == 1 and _asked(13) == 0
    assert len(kinds("customer_seller_ticket")) == 2 and not kinds("seller_ticket_late")
    assert any(m["kind"] == "ticket_reminder" for m in mail.SYNC_FOR_TESTS)
    assert _asked(25) == 1 and _asked(48) == 0
    assert kinds("seller_ticket_late")


def test_no_reminder_after_upload(client, setup, sold):
    upload(client, setup["seller"], sold["order_number"])
    assert _asked(30) == 0


def test_admin_can_ask_the_seller_again(client, setup, sold):
    url = f"/api/admin/orders/{sold['id']}/ask-seller"
    assert client.post(url, headers=setup["seller"]).status_code == 403
    assert client.post(url, headers=setup["admin"]).json() == {"sent": ["email", "telegram"]}
    assert len(kinds("customer_seller_ticket")) == 2
