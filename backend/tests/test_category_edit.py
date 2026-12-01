"""Editing a concert's ticket categories: reordering by retyping names must save, and never move listings."""
from conftest import png_bytes


def _put(client, setup, c, rows):
    body = {"artist_id": setup["artist"]["id"], "title": c["title"], "venue": c["venue"], "city": c["city"],
            "country": c["country"], "starts_at": c["starts_at"], "extra_dates": [], "categories": rows}
    return client.put(f"/api/admin/concerts/{c['id']}", headers=setup["admin"], json=body)


def _cats(client, setup, c):
    return client.get(f"/api/admin/concerts/{c['id']}", headers=setup["admin"]).json()["categories"]


def test_swapping_names_between_rows_saves_and_keeps_listings(client, setup):
    c = setup["concert"]                                  # categories: VIP, CAT 1
    cats = _cats(client, setup, c)
    vip, cat1 = cats[0], cats[1]
    data = {"concert_id": c["id"], "category_id": vip["id"], "original_price": "90", "price": "100", "quantity": 1,
            "seat_info": "A1", "ticket_type": "e_ticket", "contact_name": "Sok", "contact_telegram": "@sok_seller",
            "payout_method": "ABA", "payout_account_name": "SOK", "payout_account_number": "000111222",
            "confirm_owner": "true"}
    l = client.post("/api/sell/listings", headers=setup["seller"], data=data,
                    files=[("files", ("t.png", png_bytes(), "image/png")), ("receipts", ("r.png", png_bytes(), "image/png"))])
    assert l.status_code == 201, l.text
    # the admin "reorders" by typing CAT 1 into the VIP row and VIP into the CAT 1 row, and adds CAT 2
    r = _put(client, setup, c, [{"id": vip["id"], "name": "CAT 1"}, {"id": cat1["id"], "name": "VIP"},
                                {"name": "CAT 2"}])
    assert r.status_code == 200, r.text
    after = {x["name"]: x for x in _cats(client, setup, c)}
    assert [x["name"] for x in sorted(after.values(), key=lambda x: x["sort_order"])] == ["CAT 1", "VIP", "CAT 2"]
    assert after["VIP"]["id"] == vip["id"] and after["CAT 1"]["id"] == cat1["id"]   # rows kept their identity
    assert client.get(f"/api/admin/listings/{l.json()['id']}", headers=setup["admin"]).json()["category"] == "VIP"


def test_real_rename_and_duplicate_names(client, setup):
    c = setup["concert"]
    vip, cat1 = _cats(client, setup, c)[:2]
    assert _put(client, setup, c, [{"id": vip["id"], "name": "VIP Package"}, {"id": cat1["id"], "name": "CAT 1"}]).status_code == 200
    names = {x["id"]: x["name"] for x in _cats(client, setup, c)}
    assert names[vip["id"]] == "VIP Package"
    r = _put(client, setup, c, [{"id": vip["id"], "name": "CAT 1"}, {"id": cat1["id"], "name": "cat 1"}])
    assert r.status_code == 422 and "listed twice" in r.text
