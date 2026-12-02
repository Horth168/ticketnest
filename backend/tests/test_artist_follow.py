"""Follow an artist: fans hear about new concerts (once) and new tickets for that artist."""
from conftest import create_listing

from app.services import email as mail


def _mails(kind, to="buyer@example.com"):
    return [m for m in mail.SYNC_FOR_TESTS if m["kind"] == kind and m["to"] == to]


def test_follow_unfollow(client, setup):
    slug = setup["artist"]["slug"]
    assert client.get(f"/api/artists/{slug}/follow").json() == {"following": False, "followers": 0}
    assert client.post(f"/api/artists/{slug}/follow").status_code == 401           # must be signed in
    assert client.post(f"/api/artists/{slug}/follow", headers=setup["buyer"]).json()["following"] is True
    client.post(f"/api/artists/{slug}/follow", headers=setup["buyer"])              # twice is fine
    assert client.get(f"/api/artists/{slug}/follow", headers=setup["buyer"]).json() == {"following": True, "followers": 1}
    assert client.delete(f"/api/artists/{slug}/follow", headers=setup["buyer"]).json()["following"] is False
    assert client.get(f"/api/artists/{slug}/follow").json()["followers"] == 0
    assert client.post("/api/artists/nobody/follow", headers=setup["buyer"]).status_code == 404


def test_followers_hear_about_new_concert_once(client, setup):
    a = setup["artist"]
    client.post(f"/api/artists/{a['slug']}/follow", headers=setup["buyer"])
    body = {"artist_id": a["id"], "title": "Encore Night", "venue": "Arena", "city": "Phnom Penh", "country": "Cambodia",
            "starts_at": setup["concert"]["starts_at"], "categories": [{"name": "VIP"}], "is_published": False}
    c = client.post("/api/admin/concerts", headers=setup["admin"], json=body).json()
    assert not _mails("artist_concert")                                              # hidden: nobody told yet
    for _ in range(2):
        client.put(f"/api/admin/concerts/{c['id']}", headers=setup["admin"], json={**body, "is_published": True, "extra_dates": []})
    sent = _mails("artist_concert")
    assert len(sent) == 1 and "Encore Night" in sent[0]["subject"]


def test_followers_hear_about_new_tickets(client, setup):
    client.post(f"/api/artists/{setup['artist']['slug']}/follow", headers=setup["buyer"])
    client.post(f"/api/artists/{setup['artist']['slug']}/follow", headers=setup["seller"])   # sellers are not told about their own
    l = create_listing(client, setup)
    assert client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"]).status_code == 200
    assert len(_mails("concert_alert")) == 1
    assert not _mails("concert_alert", "seller@example.com")


def test_sold_this_week_is_in_concert_detail(client, setup):
    r = client.get(f"/api/concerts/{setup['concert']['slug']}").json()
    assert r["sold_week"] == 0
