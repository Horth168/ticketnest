"""The same seller listing the same ticket twice is stopped; lowering the price of a live listing keeps it on sale."""
from conftest import TG_SENT, png_bytes


def _list(client, setup, **kw):
    c = setup["concert"]
    data = {"concert_id": c["id"], "category_id": c["categories"][0]["id"], "original_price": "90", "price": "100",
            "quantity": 1, "seat_info": "Sec 401 Row B", "ticket_type": "e_ticket", "contact_name": "Sok Seller",
            "contact_telegram": "@sok_seller", "payout_method": "ABA", "payout_account_name": "SOK",
            "payout_account_number": "000111222", "confirm_owner": "true", **kw}
    return client.post("/api/sell/listings", headers=setup["seller"], data=data,
                       files=[("files", ("t.png", png_bytes(), "image/png")), ("receipts", ("r.png", png_bytes(), "image/png"))])


def test_same_ticket_twice_is_stopped_unless_seller_says_different(client, setup):
    first = _list(client, setup).json()
    # same seat written a little differently, cheaper price: stopped, seller told to edit the first one
    r = _list(client, setup, price="80", seat_info="sec 401, row b")
    assert r.status_code == 409, r.text
    assert f"#{first['id']}" in r.json()["detail"]
    assert r.json()["errors"][0] == {"field": "duplicate_of", "message": str(first["id"])}
    # a different seat or a different category is fine
    assert _list(client, setup, seat_info="Sec 402").status_code == 201
    assert _list(client, setup, category_id=setup["concert"]["categories"][1]["id"]).status_code == 201
    # the seller insists it is another ticket: accepted, and the admins are warned
    TG_SENT.clear()
    second = _list(client, setup, price="80", seat_info="Sec 401 Row B", different_ticket="true")
    assert second.status_code == 201
    alert = next(m for m in TG_SENT if m["kind"] == "listing_new")
    assert f"Possible duplicate of listing #{first['id']}" in alert["text"]
    admin = client.get(f"/api/admin/listings/{second.json()['id']}", headers=setup["admin"]).json()
    assert admin["duplicate_of"]["id"] == first["id"]


def test_lowering_price_keeps_live_listing_on_sale(client, setup):
    l = _list(client, setup).json()
    assert client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"]).status_code == 200
    TG_SENT.clear()
    edit = {"price": "85", "quantity": 1, "seat_info": "Sec 401 Row B", "notes": ""}
    r = client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json=edit)
    assert r.status_code == 200 and r.json()["status"] == "available" and r.json()["price_cents"] == 8500
    assert any(m["kind"] == "listing_price" and "$100.00" in m["text"] for m in TG_SENT)
    assert not any(m["kind"] == "listing_new" for m in TG_SENT)
    # raising the price (or changing the seat) goes back to review
    r = client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json={**edit, "price": "120"})
    assert r.json()["status"] == "pending"
    assert client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"]).status_code == 200
    r = client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json={**edit, "price": "90", "seat_info": "Sec 1"})
    assert r.json()["status"] == "pending"
