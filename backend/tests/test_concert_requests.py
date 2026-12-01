"""Customers request a concert that isn't on TicketNest; admins approve (website or Telegram) or reject."""
from datetime import timedelta

from conftest import TG_SENT

from app.database import SessionLocal
from app.models import Concert, ConcertRequest
from app.routers.telegram import handle_update
from app.services import alerts, email as mail
from app.utils import utcnow


def _body(**kw):
    d = {"artist_name": "SEVENTEEN", "title": "SEVENTEEN Right Here Tour", "venue": "Rajamangala Stadium",
         "city": "Bangkok", "country": "Thailand", "starts_at": (utcnow() + timedelta(days=40)).isoformat(),
         "categories": "VIP, CAT 1, CAT 1", "link": "https://example.com/announce", "notes": "I have 2 VIP"}
    d.update(kw)
    return d


def _admin_texts():
    return [m["text"] for m in TG_SENT if m["kind"] == "concert_request"]


def test_request_then_approve_on_website(client, setup):
    r = client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body())
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert r.json()["status"] == "pending"
    assert any("CONCERT REQUEST" in t and "SEVENTEEN" in t for t in _admin_texts())
    assert next(m for m in TG_SENT if m["kind"] == "concert_request")["buttons"][0][0]["callback_data"] == f"creq:ok:{rid}"
    assert client.get("/api/sell/concert-requests", headers=setup["seller"]).json()[0]["id"] == rid
    # customers can't approve
    assert client.post(f"/api/admin/concert-requests/{rid}/approve", headers=setup["buyer"], json={}).status_code == 403
    lst = client.get("/api/admin/concert-requests", headers=setup["admin"]).json()
    assert lst["pending"] == 1 and lst["items"][0]["user"]["name"] == "Sok Seller"
    mail.SYNC_FOR_TESTS.clear()
    a = client.post(f"/api/admin/concert-requests/{rid}/approve", headers=setup["admin"], json={"title": "SEVENTEEN Right Here in Bangkok"})
    assert a.status_code == 200, a.text
    c = a.json()["concert"]
    assert a.json()["status"] == "approved" and c["is_published"] and c["title"] == "SEVENTEEN Right Here in Bangkok"
    page = client.get(f"/api/concerts/{c['slug']}").json()
    assert [k["name"] for k in page["categories"]] == ["VIP", "CAT 1"]     # duplicates removed
    assert any(e["kind"] == "concert_request" for e in mail.SYNC_FOR_TESTS)
    # the seller can now list tickets for it
    assert client.post(f"/api/admin/concert-requests/{rid}/approve", headers=setup["admin"], json={}).status_code == 409


def test_telegram_buttons_approve_and_reject(client, setup):
    r1 = client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body()).json()["id"]
    r2 = client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body(artist_name="IVE", title="IVE Show", categories="")).json()["id"]
    with SessionLocal() as s:
        # a non-admin pressing the button changes nothing
        handle_update(s, {"callback_query": {"id": "x", "from": {"id": 55}, "data": f"creq:ok:{r1}", "message": {"chat": {"id": 55}, "message_id": 1}}})
        assert s.get(ConcertRequest, r1).status.value == "pending"
        handle_update(s, {"callback_query": {"id": "y", "from": {"id": 777}, "data": f"creq:ok:{r1}", "message": {"chat": {"id": 777}, "message_id": 2}}})
        handle_update(s, {"callback_query": {"id": "z", "from": {"id": 777}, "data": f"creq:no:{r2}", "message": {"chat": {"id": 777}, "message_id": 3}}})
        req1, req2 = s.get(ConcertRequest, r1), s.get(ConcertRequest, r2)
        assert req1.status.value == "approved" and req1.concert.is_published
        assert req2.status.value == "rejected" and req2.admin_note
        assert [c.name for c in s.get(Concert, req1.concert_id).categories] == ["VIP", "CAT 1"]


def test_duplicate_links_to_existing_concert(client, setup):
    c = setup["concert"]   # "World Tour Test Show" by BLACKPINK, 30 days from now
    with SessionLocal() as s:     # a hidden (not yet published) concert can't be found by customers
        row = s.get(Concert, c["id"])
        row.is_published = False
        starts = row.starts_at
        s.commit()
    r = client.post("/api/sell/concert-requests", headers=setup["seller"],
                    json=_body(artist_name="blackpink", title="BP Bangkok", starts_at=starts.isoformat())).json()
    item = client.get("/api/admin/concert-requests", headers=setup["admin"]).json()["items"][0]
    assert item["possible_duplicate"]["id"] == c["id"]
    a = client.post(f"/api/admin/concert-requests/{r['id']}/approve", headers=setup["admin"], json={}).json()
    assert a["concert"]["id"] == c["id"]          # no second copy of the same concert
    with SessionLocal() as s:
        assert s.query(Concert).count() == 1


def test_request_limits_and_validation(client, setup):
    assert client.post("/api/sell/concert-requests", json=_body()).status_code == 401
    assert client.post("/api/sell/concert-requests", headers=setup["seller"],
                       json=_body(starts_at=(utcnow() - timedelta(days=1)).isoformat())).status_code == 422
    assert client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body(link="javascript:alert(1)")).status_code == 422
    for name in ("IVE", "TWICE", "NCT"):
        assert client.post("/api/sell/concert-requests", headers=setup["seller"],
                           json=_body(artist_name=name, title=f"{name} Show")).status_code == 201
    assert client.post("/api/sell/concert-requests", headers=setup["seller"],
                       json=_body(artist_name="ATEEZ", title="ATEEZ Show")).status_code == 429


def test_in_app_browser_errors_are_not_alerted():
    alerts._seen.clear(); alerts._sent.clear(); alerts._sent_web.clear()
    assert alerts.client_error("Error invoking postMessage: Java object is gone", "/", "navigation_performance_logger_android:1") is False
    assert alerts.client_error("TypeError: x is undefined", "/", "index.js:1") is True


def test_already_listed_concert_cannot_be_requested(client, setup):
    c = setup["concert"]   # "World Tour Test Show" by BLACKPINK, published, 30 days from now
    with SessionLocal() as s:
        starts = s.get(Concert, c["id"]).starts_at
    # the form warns while typing, even when the tour name is typed into the artist box
    m = client.get("/api/sell/concert-requests/match", headers=setup["seller"],
                   params={"artist": "BLACKPINK WORLD TOUR"}).json()
    assert [x["slug"] for x in m] == [c["slug"]]
    assert client.get("/api/sell/concert-requests/match", headers=setup["seller"], params={"artist": "IVE"}).json() == []
    # and the server refuses the request for the same show (a day off still counts)
    r = client.post("/api/sell/concert-requests", headers=setup["seller"],
                    json=_body(artist_name="blackpink world tour", title="BP in Bangkok",
                               starts_at=(starts + timedelta(days=1)).isoformat()))
    assert r.status_code == 409 and "already on TicketNest" in r.json()["detail"]
    assert not _admin_texts()                       # admins are not bothered
    # a different show by the same artist months later is still allowed
    assert client.post("/api/sell/concert-requests", headers=setup["seller"],
                       json=_body(artist_name="BLACKPINK", starts_at=(starts + timedelta(days=90)).isoformat())).status_code == 201


def test_same_request_cannot_be_sent_twice(client, setup):
    rid = client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body()).json()["id"]
    again = client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body(title="SEVENTEEN again"))
    assert again.status_code == 409 and "already asked" in again.json()["detail"]
    assert client.post(f"/api/admin/concert-requests/{rid}/reject", headers=setup["admin"],
                       json={"reason": "Not announced yet"}).status_code == 200
    after = client.post("/api/sell/concert-requests", headers=setup["seller"], json=_body())
    assert after.status_code == 409 and "Not announced yet" in after.json()["detail"]
    assert len(_admin_texts()) == 1
    # another customer can still ask
    assert client.post("/api/sell/concert-requests", headers=setup["buyer"], json=_body()).status_code == 201
