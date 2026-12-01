"""After the last show day starts, the concert page says it has ended and nothing can be bought."""
from datetime import timedelta

from app.database import SessionLocal
from app.models import Concert, ConcertStatus
from app.utils import utcnow


def test_ended_and_cancelled_flags(client, setup):
    c = setup["concert"]
    page = client.get(f"/api/concerts/{c['slug']}").json()
    assert page["ended"] is False and page["cancelled"] is False
    with SessionLocal() as s:
        row = s.get(Concert, c["id"])
        row.starts_at = utcnow() - timedelta(days=1)
        s.commit()
    with SessionLocal() as s:          # called directly: the public page is cached for a few seconds
        row = s.get(Concert, c["id"])
        from app.routers.catalog import _concert_detail
        out = _concert_detail(c["slug"], s, None)
        assert out["ended"] is True and out["on_sale"] is False and out["listings"] == []
        row.status = ConcertStatus.cancelled
        row.starts_at = utcnow() + timedelta(days=5)
        s.commit()
        out = _concert_detail(c["slug"], s, None)
        assert out["cancelled"] is True and out["ended"] is False
