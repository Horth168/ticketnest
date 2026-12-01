"""Two-day concerts: one concert with several show days; each listing (and so each order) is for one day."""
from datetime import timedelta

from conftest import checkout, png_bytes

from app.database import SessionLocal
from app.models import Order
from app.utils import as_aware, utcnow


def _concert(client, setup, days=(30, 31)):
    admin = setup["admin"]
    d1 = utcnow().replace(second=0, microsecond=0) + timedelta(days=days[0])
    extra = [(d1 + timedelta(days=n - days[0])).isoformat() for n in days[1:]]
    r = client.post("/api/admin/concerts", headers=admin, json={
        "artist_id": setup["artist"]["id"], "title": "BIGBANG Cosmo Jakarta", "venue": "JIS", "city": "Jakarta",
        "country": "Indonesia", "starts_at": d1.isoformat(), "extra_dates": extra + [d1.isoformat()],   # duplicate ignored
        "categories": [{"name": "VIP"}]})
    assert r.status_code == 201, r.text
    return r.json()


def _list(client, setup, c, show_at=""):
    return client.post("/api/sell/listings", headers=setup["seller"], data={
        "concert_id": c["id"], "category_id": c["categories"][0]["id"], "original_price": "90", "price": "100",
        "quantity": 2, "seat_info": "A1", "ticket_type": "e_ticket", "contact_name": "Sok Seller",
        "contact_telegram": "@sok_seller", "payout_method": "ABA", "payout_account_name": "SOK",
        "payout_account_number": "000111222", "confirm_owner": "true", "show_at": show_at},
        files=[("files", ("t.png", png_bytes(), "image/png")), ("receipts", ("r.png", png_bytes(), "image/png"))])


def test_two_day_concert_listing_and_order_use_the_chosen_day(client, setup):
    c = _concert(client, setup)
    page = client.get(f"/api/concerts/{c['slug']}").json()
    assert len(page["days"]) == 2 and page["ends_at"] == page["days"][1]
    # a seller must pick a day, and it must be one of the concert's days
    assert _list(client, setup, c).status_code == 422
    assert _list(client, setup, c, show_at=(utcnow() + timedelta(days=5)).isoformat()).status_code == 422
    r = _list(client, setup, c, show_at=page["days"][1])
    assert r.status_code == 201, r.text
    l = r.json()
    assert l["show_at"] == page["days"][1]
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    shown = client.get(f"/api/concerts/{c['slug']}").json()["listings"]
    assert shown[0]["show_at"] == page["days"][1]
    assert shown[0]["show_day"] == 2 and shown[0]["show_days"] == 2          # buyers see "Day 2"
    o = checkout(client, setup["buyer"], l["id"]).json()
    assert o["item"]["show_day"] == 2
    with SessionLocal() as s:
        assert s.get(Order, o["id"]).items[0].show_text.startswith("Day 2 · ")   # emails, invoice, Telegram
    with SessionLocal() as s:
        it = s.get(Order, o["id"]).items[0]
        assert as_aware(it.concert_starts_at).isoformat() == page["days"][1]   # payout hold & report window follow day 2


def test_one_day_concert_needs_no_day(client, setup):
    c = setup["concert"]
    r = _list(client, setup, c)
    assert r.status_code == 201 and r.json()["show_at"] is None and r.json()["show_day"] is None
    assert r.json()["event_at"]
    assert len(client.get(f"/api/concerts/{c['slug']}").json()["days"]) == 1


def test_cannot_remove_a_day_that_has_listings(client, setup):
    c = _concert(client, setup)
    page = client.get(f"/api/concerts/{c['slug']}").json()
    assert _list(client, setup, c, show_at=page["days"][1]).status_code == 201
    body = {"artist_id": setup["artist"]["id"], "title": c["title"], "venue": "JIS", "city": "Jakarta", "country": "Indonesia",
            "starts_at": page["days"][0], "extra_dates": [], "categories": [{"id": c["categories"][0]["id"], "name": "VIP"}]}
    r = client.put(f"/api/admin/concerts/{c['id']}", headers=setup["admin"], json=body)
    assert r.status_code == 409 and "Keep that show day" in r.text
    # editing other fields while keeping both days works, and saving twice never moves the dates
    body["extra_dates"] = [page["days"][1]]
    for _ in range(2):
        assert client.put(f"/api/admin/concerts/{c['id']}", headers=setup["admin"], json=body).status_code == 200
    assert client.get(f"/api/concerts/{c['slug']}").json()["days"] == page["days"]


def test_concert_stays_on_sale_until_last_day(client, setup):
    c = _concert(client, setup, days=(30, 31))
    from app.models import Concert
    with SessionLocal() as s:
        row = s.get(Concert, c["id"])
        row.starts_at = utcnow() - timedelta(hours=2)          # day 1 already started
        row.extra_dates = [(utcnow() + timedelta(days=1)).isoformat()]
        s.commit()
        assert as_aware(row.ends_at) > utcnow()
    slugs = [x["slug"] for x in client.get("/api/concerts").json()["items"]]
    assert c["slug"] in slugs
