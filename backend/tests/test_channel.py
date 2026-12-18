"""Public Telegram channel: new concerts, new tickets and price drops are posted with Buy / Sell buttons."""
from conftest import TG_SENT, png_bytes

from app.config import settings
from app.services import channel


def _channel(client, setup, value="https://t.me/ticketnestchannel"):
    return client.put("/api/admin/settings/telegram", headers=setup["admin"], json={"channel_id": value})


def _list(client, setup, **kw):
    c = setup["concert"]
    data = {"concert_id": c["id"], "category_id": c["categories"][0]["id"], "original_price": "90", "price": "100",
            "quantity": 2, "seat_info": "Sec 401", "ticket_type": "e_ticket", "contact_name": "Sok Seller",
            "contact_telegram": "@sok_seller", "payout_method": "ABA", "payout_account_name": "SOK",
            "payout_account_number": "000111222", "confirm_owner": "true", **kw}
    return client.post("/api/sell/listings", headers=setup["seller"], data=data,
                       files=[("files", ("t.png", png_bytes(), "image/png")), ("receipts", ("r.png", png_bytes(), "image/png"))]).json()


def _posts(kind):
    return [m for m in TG_SENT if m["kind"] == kind]


def test_channel_name_is_cleaned_and_validated(client, setup):
    assert channel.clean_channel("https://t.me/ticketnestchannel") == "@ticketnestchannel"
    assert channel.clean_channel("ticketnestchannel") == "@ticketnestchannel"
    assert channel.clean_channel("-1001234567890") == "-1001234567890"
    assert _channel(client, setup, "not a channel!").status_code == 422
    r = _channel(client, setup)
    assert r.status_code == 200 and r.json()["channel_id"] == "@ticketnestchannel"


def test_new_ticket_and_price_drop_are_posted_once(client, setup, monkeypatch):
    monkeypatch.setattr(settings, "SITE_URL", "https://ticketnest.example")
    _channel(client, setup)
    l = _list(client, setup)
    assert not _posts("channel_listing")                      # pending listings are never posted
    TG_SENT.clear()
    assert client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"]).status_code == 200
    post = _posts("channel_listing")[0]
    assert post["chat"] == "@ticketnestchannel"
    assert "NEW TICKET ON SALE" in post["text"] and "Sec 401" in post["text"] and "2 tickets left" in post["text"] and "<blockquote>" in post["text"]
    assert "Sok" not in post["text"] and "000111222" not in post["text"]        # nothing private
    slug = setup["concert"]["slug"]
    assert post["buttons"][0][0]["url"] == f"https://ticketnest.example/concerts/{slug}"
    assert post["buttons"][0][1]["url"] == f"https://ticketnest.example/sell?concert={slug}"
    assert post["buttons"][0][0]["style"] == "success" and post["buttons"][0][1]["style"] == "danger"
    # a price drop is posted; a price rise is not
    TG_SENT.clear()
    edit = {"price": "80", "quantity": 2, "seat_info": "Sec 401", "notes": ""}
    assert client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json=edit).json()["status"] == "available"
    drop = _posts("channel_listing")[0]
    assert "PRICE DROP" in drop["text"] and "<s>" in drop["text"]
    TG_SENT.clear()
    client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json={**edit, "price": "120"})
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    assert not _posts("channel_listing")                      # re-approval after an edit: not posted again


def test_new_concert_posted_and_switch_off(client, setup):
    _channel(client, setup)
    a = setup["artist"]
    body = {"artist_id": a["id"], "title": "Encore Night", "venue": "Arena", "city": "Phnom Penh", "country": "Cambodia",
            "starts_at": setup["concert"]["starts_at"], "categories": [{"name": "VIP"}], "is_published": False}
    c = client.post("/api/admin/concerts", headers=setup["admin"], json=body).json()
    assert not _posts("channel_concert")                      # hidden concerts are not announced
    client.put(f"/api/admin/concerts/{c['id']}", headers=setup["admin"], json={**body, "is_published": True, "extra_dates": []})
    client.put(f"/api/admin/concerts/{c['id']}", headers=setup["admin"], json={**body, "is_published": True, "extra_dates": []})
    assert len(_posts("channel_concert")) == 1 and "Encore Night" in _posts("channel_concert")[0]["text"]
    assert client.post(f"/api/admin/concerts/{c['id']}/announce", headers=setup["admin"]).status_code == 200
    assert len(_posts("channel_concert")) == 2                # posted again on request
    client.put("/api/admin/settings/telegram", headers=setup["admin"], json={"channel_posts": False})
    assert client.post(f"/api/admin/concerts/{c['id']}/announce", headers=setup["admin"]).status_code == 400


def test_website_links_to_the_public_channel(client, setup):
    client.put("/api/admin/settings/telegram", json={"channel_id": "https://t.me/ticketnestchannel"}, headers=setup["admin"])
    assert client.get("/api/settings/public").json()["telegram"]["channel_url"] == "https://t.me/ticketnestchannel"


def test_price_drop_that_needed_approval_is_posted_after_it(client, setup):
    """A lower price together with another change is reviewed first; the drop is announced on approval."""
    _channel(client, setup)
    l = _list(client, setup)
    ok = lambda: client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    edit = lambda **kw: client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json=kw).json()
    ok()
    TG_SENT.clear()
    assert edit(price="80", original_price="85")["status"] == "pending"
    assert not _posts("channel_listing")                      # nothing public before the review
    alert = _posts("listing_new")[0]["text"]
    assert "EDITED LISTING" in alert and "NEW LISTING" not in alert and "$100.00 → <b>$80.00</b>" in alert
    ok()
    drop = _posts("channel_listing")
    assert len(drop) == 1 and "PRICE DROP" in drop[0]["text"] and "NEW TICKET" not in drop[0]["text"]
    # same price, other change: approved without another post
    TG_SENT.clear()
    edit(seat_info="Sec 402")
    assert "→" not in _posts("listing_new")[0]["text"]
    ok()
    assert not _posts("channel_listing")
    # a drop already announced on the spot is not announced again by a later approval
    edit(price="70")
    TG_SENT.clear()
    edit(seat_info="Sec 403")
    ok()
    assert not _posts("channel_listing")


def test_edit_before_first_approval_is_still_a_new_ticket(client, setup):
    _channel(client, setup)
    l = _list(client, setup)
    client.patch(f"/api/sell/listings/{l['id']}", headers=setup["seller"], json={"price": "80"})
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    posts = _posts("channel_listing")
    assert len(posts) == 1 and "NEW TICKET ON SALE" in posts[0]["text"]
