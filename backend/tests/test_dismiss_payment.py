from conftest import checkout, create_listing, payway_msg

from app.database import SessionLocal
from app.services import payway


def test_dismiss_unmatched_payment(client, setup):
    with SessionLocal() as s:
        assert payway.handle(s, payway_msg("0.11", "445566")) == "unmatched"
    rows = lambda q="": client.get(f"/api/admin/payments{q}", headers=setup["admin"]).json()["notifications"]  # noqa: E731
    url = f"/api/admin/payments/notifications/{rows()[0]['id']}/dismiss"
    assert client.post(url, headers=setup["buyer"]).status_code == 403
    assert client.post(url, headers=setup["admin"]).status_code == 200
    assert rows() == []
    assert [n["trx_id"] for n in rows("?outcome=dismissed")] == ["445566"]
    # the same bank transaction seen again is not reported a second time
    with SessionLocal() as s:
        assert payway.handle(s, payway_msg("0.11", "445566")) == "duplicate"


def test_cannot_dismiss_a_matched_payment(client, setup):
    l = create_listing(client, setup)
    client.post(f"/api/admin/listings/{l['id']}/approve", headers=setup["admin"])
    assert checkout(client, setup["buyer"], l["id"]).status_code in (200, 201)
    with SessionLocal() as s:
        assert payway.handle(s, payway_msg("115.00", "445567")) == "matched"
    n = client.get("/api/admin/payments", headers=setup["admin"]).json()["notifications"][0]
    assert client.post(f"/api/admin/payments/notifications/{n['id']}/dismiss", headers=setup["admin"]).status_code == 400
