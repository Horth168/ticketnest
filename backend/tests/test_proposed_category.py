"""Sellers whose seat category isn't listed can type their own; approving the listing makes it permanent."""
from conftest import TG_SENT, png_bytes

from app.database import SessionLocal
from app.models import TicketCategory


def _list(client, setup, **kw):
    c = setup["concert"]
    data = {"concert_id": c["id"], "original_price": "90", "price": "100", "quantity": 1, "seat_info": "Sec 401",
            "ticket_type": "e_ticket", "contact_name": "Sok Seller", "contact_telegram": "@sok_seller",
            "payout_method": "ABA", "payout_account_name": "SOK", "payout_account_number": "000111222",
            "confirm_owner": "true", **kw}
    return client.post("/api/sell/listings", headers=setup["seller"], data=data,
                       files=[("files", ("t.png", png_bytes(), "image/png")), ("receipts", ("r.png", png_bytes(), "image/png"))])


def test_new_category_hidden_until_listing_approved(client, setup):
    slug = setup["concert"]["slug"]
    r = _list(client, setup, new_category="  CAT  8 ")
    assert r.status_code == 201, r.text
    l = r.json()
    assert l["category"] == "CAT 8"
    # not public yet: buyers and other sellers don't see it
    assert "CAT 8" not in [k["name"] for k in client.get(f"/api/concerts/{slug}").json()["categories"]]
    alert = next(m for m in TG_SENT if m["kind"] == "listing_new")
    assert "New category requested" in alert["text"] and "CAT 8" in alert["text"]
    admin_view = client.get(f"/api/admin/listings/{l['id']}", headers=setup["admin"]).json()
    assert admin_view["category_proposed"] is True
    # a second seller typing the same name (any case) reuses it instead of making a duplicate
    assert _list(client, setup, new_category="cat 8", seat_info="Sec 402").json()["category"] == "CAT 8"
    with SessionLocal() as s:
        assert s.query(TicketCategory).filter(TicketCategory.name == "CAT 8").count() == 1
    # approving the listing makes the category permanent and public
    assert client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"]).status_code == 200
    cats = client.get(f"/api/concerts/{slug}").json()["categories"]
    assert "CAT 8" in [k["name"] for k in cats]
    with SessionLocal() as s:
        row = s.query(TicketCategory).filter(TicketCategory.name == "CAT 8").one()
        assert row.is_active and not row.is_proposed


def test_existing_category_name_is_reused_and_empty_rejected(client, setup):
    r = _list(client, setup, new_category="vip")          # VIP already exists
    assert r.status_code == 201 and r.json()["category"] == "VIP"
    with SessionLocal() as s:
        assert s.query(TicketCategory).filter(TicketCategory.name.ilike("vip")).count() == 1
    assert _list(client, setup).status_code == 400         # neither a category nor a new name
